"""Paper Scout backend app shell.

Endpoint paths, request/response shapes, and auth here follow
extension/BACKEND_HANDOFF.md, the contract the extension client already
implements and validates against.
"""

import hmac
import logging

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.chat import answer_chat_question
from app.config import settings
from app.investigate import run_investigation
from app.models import (
    ChatRequest,
    ChatResponse,
    InvestigationRequest,
    InvestigationResponse,
)

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
# httpx logs every request URL at INFO. Those URLs contain the user's search
# text and, for OpenAlex, the API key, so keep httpx at WARNING.
logging.getLogger("httpx").setLevel(logging.WARNING)
logger = logging.getLogger("paper_scout")

app = FastAPI(title="Paper Scout Backend")

# Only browser extensions may call this API from a browser. Ordinary websites
# get no CORS headers, so a page you visit cannot read answers from your local
# backend. Set ALLOWED_ORIGINS=chrome-extension://<id> to pin one extension.
_cors = (
    {"allow_origins": settings.allowed_origins}
    if settings.allowed_origins
    else {"allow_origin_regex": r"^chrome-extension://[a-p]{32}$"}
)
app.add_middleware(
    CORSMiddleware,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type", "Accept"],
    **_cors,
)

_CUSTOM_AI_DETAIL = "Custom AI overrides ('ai' field) are not supported yet."


async def verify_backend_token(authorization: str | None = Header(default=None)) -> None:
    """Optional bearer-token auth, per extension/BACKEND_HANDOFF.md.

    If BACKEND_TOKEN isn't configured, every request is accepted (local dev
    default). If it is configured, a missing or mismatched header is rejected
    with 401, which the extension maps to "check the backend token in
    Settings". The comparison is constant-time.
    """
    if not settings.backend_token:
        return
    expected = f"Bearer {settings.backend_token}".encode()
    if not hmac.compare_digest((authorization or "").encode(), expected):
        raise HTTPException(status_code=401, detail="Missing or invalid backend token.")


@app.exception_handler(Exception)
async def unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    """Return a short JSON error instead of a stack trace or provider payload."""
    logger.error("Unhandled %s on %s", type(exc).__name__, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "Paper Scout hit an unexpected error. Check the backend logs."},
    )


@app.get("/health", dependencies=[Depends(verify_backend_token)])
async def health() -> dict:
    return {"status": "ok", "apiVersion": "1.0"}


@app.post(
    "/v1/investigations",
    response_model=InvestigationResponse,
    dependencies=[Depends(verify_backend_token)],
)
async def investigate(payload: InvestigationRequest) -> InvestigationResponse:
    """Claim Investigator: search scholarly sources for the highlighted
    claim and classify results as supporting/contradicting/qualifying/
    related evidence. See app.investigate.run_investigation."""
    try:
        return await run_investigation(payload)
    except ValueError as exc:
        if str(exc) == "custom_ai_not_supported":
            raise HTTPException(status_code=422, detail=_CUSTOM_AI_DETAIL) from exc
        raise


@app.post(
    "/v1/chat",
    response_model=ChatResponse,
    dependencies=[Depends(verify_backend_token)],
)
async def chat(payload: ChatRequest) -> ChatResponse:
    """Chat with Paper: answer a question grounded only in the current
    paper's content. Called by the extension sidebar."""
    try:
        return await answer_chat_question(payload)
    except ValueError as exc:
        if str(exc) == "custom_ai_not_supported":
            raise HTTPException(status_code=422, detail=_CUSTOM_AI_DETAIL) from exc
        raise


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host=settings.host, port=settings.port, reload=True)
