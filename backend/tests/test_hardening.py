"""Regression tests for the v0.4 hardening pass: local Ollama provider,
CORS policy, placeholder keys, request limits, and log redaction."""

import logging
from unittest.mock import AsyncMock

import httpx
import pytest
from app import llm
from app.config import Settings, settings
from app.main import app
from app.providers import openalex

EXTENSION_ORIGIN = "chrome-extension://" + "a" * 32


@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "ollama")
    monkeypatch.setattr(settings, "ollama_url", "http://127.0.0.1:11434")
    monkeypatch.setattr(settings, "ollama_model", "test-local")
    monkeypatch.setattr(settings, "ollama_num_ctx", 8192)
    monkeypatch.setattr(settings, "backend_token", None)
    monkeypatch.setattr(llm, "throttle", AsyncMock())


def mock_post(monkeypatch, data, status=200):
    calls = []

    async def post(client, url, **kwargs):
        calls.append((url, kwargs))
        return httpx.Response(status, json=data, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    return calls


def api_client():
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


@pytest.mark.asyncio
async def test_ollama_needs_no_key_and_uses_json_mode(monkeypatch):
    monkeypatch.setattr(settings, "openai_api_key", None)
    monkeypatch.setattr(settings, "anthropic_api_key", None)
    calls = mock_post(
        monkeypatch,
        {"message": {"content": '{"answer": "120", "grounded": true}'}, "done_reason": "stop"},
    )
    result = await llm.answer_question("How many?", "120 participants.", {})
    assert result == {"answer": "120", "grounded": True}
    url, kwargs = calls[0]
    assert url == "http://127.0.0.1:11434/api/chat"
    body = kwargs["json"]
    assert body["model"] == "test-local"
    assert body["format"] == "json"
    assert body["stream"] is False
    assert body["options"]["num_ctx"] == 8192
    assert "headers" not in kwargs or "Authorization" not in (kwargs["headers"] or {})


@pytest.mark.asyncio
async def test_ollama_trims_long_papers_and_warns(monkeypatch):
    calls = mock_post(
        monkeypatch,
        {"message": {"content": '{"answer": "Yes", "grounded": true}'}, "done_reason": "stop"},
    )
    budget = llm.ollama_content_budget()
    paper = "Z" * (budget + 5000)
    async with api_client() as client:
        response = await client.request(
            "POST",
            "/v1/chat",
            json={
                "schemaVersion": "1.0",
                "question": "Q?",
                "pageContent": paper,
                "pageMetadata": {"url": "https://example.org"},
            },
        )
    data = response.json()
    assert response.status_code == 200
    assert data["grounded"] is True
    assert "context window" in data["warnings"][0]
    sent = calls[0][1]["json"]["messages"][1]["content"]
    assert sent.count("Z") == budget


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "status, phrase",
    [(404, "ollama pull test-local"), (500, "temporarily unavailable")],
)
async def test_ollama_errors_are_actionable(monkeypatch, status, phrase):
    mock_post(monkeypatch, {"error": "private detail"}, status)
    with pytest.raises(llm.AIError, match=phrase) as caught:
        await llm.answer_question("Q", "Paper", {})
    assert "private detail" not in str(caught.value)


@pytest.mark.asyncio
async def test_ollama_not_running(monkeypatch):
    monkeypatch.setattr(
        llm, "_call_ollama", AsyncMock(side_effect=httpx.ConnectError("refused"))
    )
    with pytest.raises(llm.AIError, match="Start Ollama"):
        await llm.answer_question("Q", "Paper", {})


@pytest.mark.asyncio
async def test_ollama_length_cutoff(monkeypatch):
    mock_post(monkeypatch, {"message": {"content": '{"answer'}, "done_reason": "length"})
    with pytest.raises(llm.AIError, match="OLLAMA_NUM_CTX"):
        await llm.answer_question("Q", "Paper", {})


@pytest.mark.asyncio
async def test_cors_allows_extensions_but_not_websites():
    async with api_client() as client:
        ok = await client.options(
            "/health",
            headers={"Origin": EXTENSION_ORIGIN, "Access-Control-Request-Method": "GET"},
        )
        assert ok.headers.get("access-control-allow-origin") == EXTENSION_ORIGIN
        bad = await client.get("/health", headers={"Origin": "https://evil.example"})
        assert "access-control-allow-origin" not in bad.headers


@pytest.mark.asyncio
async def test_backend_token(monkeypatch):
    monkeypatch.setattr(settings, "backend_token", "s3cret")
    async with api_client() as client:
        assert (await client.get("/health")).status_code == 401
        wrong = await client.get("/health", headers={"Authorization": "Bearer nope"})
        assert wrong.status_code == 401
        right = await client.get("/health", headers={"Authorization": "Bearer s3cret"})
        assert right.json() == {"status": "ok", "apiVersion": "1.0"}


@pytest.mark.asyncio
async def test_oversized_requests_are_rejected_before_ai(monkeypatch):
    calls = mock_post(monkeypatch, {})
    async with api_client() as client:
        response = await client.request(
            "POST",
            "/v1/chat",
            json={
                "schemaVersion": "1.0",
                "question": "Q?",
                "pageContent": "x" * 300_000,
                "pageMetadata": {"url": "https://example.org"},
            },
        )
    assert response.status_code == 422
    assert calls == []


def test_placeholder_keys_are_ignored(monkeypatch):
    monkeypatch.setenv("OPENALEX_API_KEY", "your_openalex_api_key_here")
    monkeypatch.setenv("HUGGINGFACE_API_KEY", "  ")
    monkeypatch.setenv("SEMANTIC_SCHOLAR_API_KEY", "real-key")
    fresh = Settings()
    assert fresh.openalex_api_key is None
    assert fresh.huggingface_api_key is None
    assert fresh.semantic_scholar_api_key == "real-key"
    assert fresh.host == "127.0.0.1"


@pytest.mark.asyncio
async def test_provider_logs_hide_keys_and_queries(monkeypatch, caplog):
    monkeypatch.setattr(settings, "openalex_api_key", "SECRET-OPENALEX-KEY")
    monkeypatch.setattr(openalex, "throttle", AsyncMock())

    async def get(client, url, **kwargs):
        request = httpx.Request("GET", url, params=kwargs.get("params"))
        return httpx.Response(403, request=request)

    monkeypatch.setattr(httpx.AsyncClient, "get", get)
    with caplog.at_level(logging.WARNING):
        assert await openalex.search("private highlighted claim") == []
    assert "HTTP 403" in caplog.text
    assert "SECRET-OPENALEX-KEY" not in caplog.text
    assert "private highlighted claim" not in caplog.text
