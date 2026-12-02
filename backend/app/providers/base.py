"""Shared normalized paper model for all provider integrations.

Every provider module (arxiv, semantic_scholar, openalex, huggingface)
converts its own response shape into a list of `NormalizedPaper` so the
rest of the backend can reason over one common representation instead of
provider-specific payloads. See docs/integrations.md, "Normalized Paper
Model".
"""

import httpx
from pydantic import BaseModel


def describe_error(exc: Exception) -> str:
    """Summarize a provider failure for logs without the request URL.

    httpx error messages include the full URL, and OpenAlex receives its API
    key as a query parameter, so logging `repr(exc)` could leak the key.
    Search text is also left out of logs because it comes from the paper the
    user is reading.
    """
    if isinstance(exc, httpx.HTTPStatusError):
        return f"HTTP {exc.response.status_code}"
    return type(exc).__name__


class NormalizedPaper(BaseModel):
    title: str
    authors: list[str] = []
    abstract: str | None = None
    year: int | None = None
    doi: str | None = None
    arxiv_id: str | None = None
    url: str | None = None
    full_text_url: str | None = None
    citation_count: int | None = None
    source: str
    provider_id: str | None = None
