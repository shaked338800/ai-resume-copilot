"""FastAPI app entrypoint: exposes /health, /analyze, and /analyze/upload."""
import logging
import math
import time
from collections import defaultdict, deque

import litellm
from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app import config, languages
from app.schemas import (
    MAX_JOB_DESCRIPTION_LENGTH,
    MAX_RESUME_TEXT_LENGTH,
    ResumeAnalysisRequest,
    ResumeAnalysisResponse,
    ResumeAnalysisResult,
)
from app.security_utils import redact_secrets, truncate
from app.services.ai_service import analyze_resume
from app.services.pdf_service import extract_text_from_pdf
from app.services.provider_errors import (
    PROVIDER_CONFIG_ERROR_BODY,
    classify_rate_limit,
    describe_provider_config_error,
    is_provider_config_error,
    rate_limit_response_body,
)

logger = logging.getLogger(__name__)

# Logged through uvicorn's logger so it shows in the server console by default:
# makes a missing/misspelled MODEL_NAME (silently falling back to the default)
# visible at startup. Model names only - never key values.
_startup_logger = logging.getLogger("uvicorn.error")
_startup_logger.info(
    "AI config: chat model=%s, embedding model=%s, GROQ_API_KEY set=%s, GEMINI_API_KEY set=%s",
    config.MODEL_NAME,
    config.EMBEDDING_MODEL,
    bool(config.GROQ_API_KEY),
    bool(config.GEMINI_API_KEY),
)
for _warning in config.startup_warnings():
    _startup_logger.warning("AI config: %s", _warning)

app = FastAPI(title="AI Resume Copilot", version="0.1.0")

# Allows the local Vite dev server and the deployed frontend (different
# origins/ports) to call this API. Methods/headers are scoped to what the
# frontend actually sends, not left wildcarded.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "https://ai-resume-copilot-six.vercel.app",
    ],
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type"],
)

# Rejects oversized requests before the body is fully read into memory.
# Content-Length can be absent or wrong (e.g. chunked encoding), so this is a
# fast-path guard, not the only guard - the upload endpoint also caps the
# actual bytes read for the PDF specifically.
MAX_REQUEST_BODY_BYTES = 10 * 1024 * 1024  # 10 MB


@app.middleware("http")
async def limit_request_body_size(request: Request, call_next):
    content_length = request.headers.get("content-length")
    if content_length is not None:
        try:
            too_large = int(content_length) > MAX_REQUEST_BODY_BYTES
        except ValueError:
            too_large = False
        if too_large:
            return JSONResponse(
                status_code=413,
                content={
                    "error": "Request too large.",
                    "message": "The request body exceeds the maximum allowed size.",
                },
            )
    return await call_next(request)


# Simple in-memory per-IP sliding-window limiter. Good enough for a single
# Render instance; resets on restart and doesn't share state across
# instances, which is an acceptable tradeoff for this app's scale.
RATE_LIMIT_WINDOW_SECONDS = 60
RATE_LIMIT_MAX_REQUESTS = 20

_rate_limit_log: dict[str, deque] = defaultdict(deque)


def _client_key(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def enforce_rate_limit(request: Request) -> None:
    now = time.monotonic()
    log = _rate_limit_log[_client_key(request)]
    while log and now - log[0] > RATE_LIMIT_WINDOW_SECONDS:
        log.popleft()
    if len(log) >= RATE_LIMIT_MAX_REQUESTS:
        raise HTTPException(
            status_code=429,
            detail="Too many requests. Please wait a minute and try again.",
        )
    log.append(now)


def reset_rate_limit_state() -> None:
    """Test-only helper: clears in-memory rate-limit counters between tests."""
    _rate_limit_log.clear()


# Exception text (provider errors, tracebacks) is never returned to the
# client - it may contain request/internal details - only this fixed message
# is. The real exception is still logged (redacted) server-side.
GENERIC_ERROR_DETAIL = "An unexpected error occurred while analyzing the resume. Please try again."

MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB - generous for a text-based resume PDF


def _rate_limit_response(exc: Exception) -> JSONResponse:
    """litellm.RateLimitError covers any provider's rate/quota limit, so this
    stays correct if MODEL_NAME/EMBEDDING_MODEL point at other providers."""
    info = classify_rate_limit(exc)
    logger.warning(
        "AI provider rate limit (%s, retry_after=%s): %s",
        info.kind.value,
        info.retry_after_seconds,
        truncate(redact_secrets(str(exc)), 300),
    )
    headers = None
    if info.retry_after_seconds is not None:
        headers = {"Retry-After": str(max(1, math.ceil(info.retry_after_seconds)))}
    return JSONResponse(status_code=429, content=rate_limit_response_body(info), headers=headers)


def _run_analysis(resume_text: str, job_description: str, endpoint: str, output_language: str = "en"):
    """Shared error handling for both analysis endpoints. Provider errors are
    mapped to fixed client messages; details only go to the (redacted) log."""
    try:
        return analyze_resume(resume_text, job_description, output_language=output_language)
    except litellm.RateLimitError as exc:
        return _rate_limit_response(exc)
    except HTTPException:
        raise
    except Exception as exc:
        if is_provider_config_error(exc):
            # Retrying won't help and the cause is server-side config, so this
            # is a 503 with a generic message; the specifics go to the log.
            logger.error("%s (during %s)", describe_provider_config_error(exc), endpoint)
            return JSONResponse(status_code=503, content=PROVIDER_CONFIG_ERROR_BODY)
        logger.exception("Unexpected error during %s: %s", endpoint, redact_secrets(str(exc)))
        raise HTTPException(status_code=500, detail=GENERIC_ERROR_DETAIL) from exc


@app.exception_handler(Exception)
async def handle_unexpected_exception(request: Request, exc: Exception) -> JSONResponse:
    """Catch-all safety net so an unforeseen bug still returns a sanitized
    response (with CORS headers - unlike an exception left to propagate to
    Starlette's default handler, which bypasses CORSMiddleware entirely)."""
    logger.exception(
        "Unhandled exception on %s %s: %s",
        request.method,
        request.url.path,
        redact_secrets(str(exc)),
    )
    return JSONResponse(
        status_code=500,
        content={"error": "Internal server error.", "message": GENERIC_ERROR_DETAIL},
    )


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post(
    "/analyze",
    response_model=ResumeAnalysisResult,
    dependencies=[Depends(enforce_rate_limit)],
)
def analyze(request: ResumeAnalysisRequest) -> ResumeAnalysisResult:
    return _run_analysis(request.resume_text, request.job_description, "/analyze", request.output_language)


@app.post(
    "/analyze/upload",
    response_model=ResumeAnalysisResult,
    dependencies=[Depends(enforce_rate_limit)],
)
def analyze_upload(
    resume_pdf: UploadFile = File(...),
    job_description: str = Form(..., min_length=1, max_length=MAX_JOB_DESCRIPTION_LENGTH),
    output_language: str = Form(default=languages.DEFAULT_OUTPUT_LANGUAGE, max_length=10),
) -> ResumeAnalysisResult:
    # Checked first, before any PDF work: an unsupported language is a client error.
    if not languages.is_supported(output_language):
        raise HTTPException(
            status_code=422,
            detail=f"Unsupported output_language. Use one of: {', '.join(languages.supported_codes())}.",
        )
    file_bytes = resume_pdf.file.read(MAX_UPLOAD_BYTES + 1)
    if len(file_bytes) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail="The uploaded PDF is too large (max 5 MB).",
        )
    if not file_bytes.startswith(b"%PDF-"):
        raise HTTPException(
            status_code=422,
            detail="The uploaded file is not a valid PDF.",
        )

    try:
        resume_text = extract_text_from_pdf(file_bytes)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        logger.warning("Failed to parse uploaded PDF: %s", redact_secrets(str(exc)))
        raise HTTPException(
            status_code=422,
            detail="Could not read the uploaded PDF. Make sure it's a valid, non-corrupted PDF file.",
        ) from exc

    # Same limit as the pasted-text endpoint (ResumeAnalysisRequest), applied
    # to the extracted text: bounds cost and avoids provider "request too
    # large" failures for very long documents.
    if len(resume_text) > MAX_RESUME_TEXT_LENGTH:
        raise HTTPException(
            status_code=422,
            detail=(
                f"The resume PDF contains too much text ({len(resume_text):,} characters; "
                f"the maximum is {MAX_RESUME_TEXT_LENGTH:,}). Please upload a shorter resume."
            ),
        )

    return _run_analysis(resume_text, job_description, "/analyze/upload", output_language)
