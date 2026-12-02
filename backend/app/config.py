"""Application configuration.

Loads environment variables from `backend/.env` (see `backend/.env.example`
for the full list of variables and what they're for) plus the process
environment, and exposes a single module-level `settings` object.

Other modules should do:

    from app.config import settings

Provider credentials are checked when making an AI request, not at import time.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

# Load backend/.env if present. This does not override variables already
# set in the real process environment.
_ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(dotenv_path=_ENV_PATH)


# Values copied from .env.example that were never filled in. Treat them as
# unset so a placeholder is never sent to a provider as a real key.
_PLACEHOLDER_PREFIXES = ("your_", "your-", "<", "changeme")


def _get_optional(name: str) -> str | None:
    value = os.environ.get(name)
    if value is None:
        return None
    value = value.strip()
    if not value or value.lower().startswith(_PLACEHOLDER_PREFIXES):
        return None
    return value


def _get_int(name: str, default: int) -> int:
    value = _get_optional(name)
    if value is None:
        return default
    try:
        return int(value)
    except ValueError:
        raise SystemExit(f"{name} must be a whole number, got {value!r}.") from None


def _get_list(name: str) -> list[str]:
    value = _get_optional(name)
    if value is None:
        return []
    return [item.strip().rstrip("/") for item in value.split(",") if item.strip()]


class Settings:
    """Runtime configuration, sourced from environment variables."""

    def __init__(self) -> None:
        # Existing setups without LLM_PROVIDER keep using Anthropic. New setups
        # start from .env.example, which selects the free local Ollama option.
        self.llm_provider = (_get_optional("LLM_PROVIDER") or "anthropic").lower()
        self.openai_api_key = _get_optional("OPENAI_API_KEY")
        self.openai_model = _get_optional("OPENAI_MODEL") or "gpt-4.1-mini"
        self.anthropic_model = _get_optional("ANTHROPIC_MODEL") or "claude-sonnet-5"
        self.anthropic_api_key: str | None = _get_optional("ANTHROPIC_API_KEY")

        # Ollama runs models on your own computer, so it needs no API key.
        self.ollama_url = (
            _get_optional("OLLAMA_URL") or "http://127.0.0.1:11434"
        ).rstrip("/")
        self.ollama_model = _get_optional("OLLAMA_MODEL") or "llama3.2"
        # Context window requested from Ollama, in tokens. Paper text is
        # trimmed to fit so the instructions are never pushed out of it.
        self.ollama_num_ctx = _get_int("OLLAMA_NUM_CTX", 16384)
        self.ollama_timeout_s = _get_int("OLLAMA_TIMEOUT", 180)

        # Optional third-party API keys.
        self.semantic_scholar_api_key: str | None = _get_optional(
            "SEMANTIC_SCHOLAR_API_KEY"
        )
        self.openalex_api_key: str | None = _get_optional("OPENALEX_API_KEY")
        self.huggingface_api_key: str | None = _get_optional("HUGGINGFACE_API_KEY")

        # Optional bearer token the extension authenticates to *this backend*
        # with (not an AI provider key). Per extension/BACKEND_HANDOFF.md: if
        # unset, the backend accepts unauthenticated requests (local dev);
        # if set, requests must carry `Authorization: Bearer <token>`.
        self.backend_token: str | None = _get_optional("BACKEND_TOKEN")

        # Browser origins allowed to call this API. By default only Chrome
        # extension pages are allowed; set ALLOWED_ORIGINS to
        # chrome-extension://<your-extension-id> to pin one extension.
        self.allowed_origins: list[str] = _get_list("ALLOWED_ORIGINS")

        # Local server address the extension calls. Bind to loopback unless
        # you deliberately expose the backend (Docker sets HOST itself).
        self.host: str = _get_optional("HOST") or "127.0.0.1"
        self.port: int = _get_int("PORT", 8787)


settings = Settings()
