"""Tests for the HTTP-level error handling, security hardening, and abuse
protection in main.py: rate limiting, sanitized error messages, upload
validation, and CORS on error paths."""
import pytest
import litellm
from fastapi.testclient import TestClient

from app import config
from app import main as main_module
from app.main import app
from tests.test_pdf_service import _build_minimal_pdf

client = TestClient(app)

EXPECTED_RATE_LIMIT_BODY = {
    "error": "Daily AI quota reached.",
    "message": (
        "The free AI provider has reached its daily usage limit. "
        "Please try again in a few minutes."
    ),
}

VERCEL_ORIGIN = "https://ai-resume-copilot-six.vercel.app"


@pytest.fixture(autouse=True)
def _reset_rate_limiter():
    """The app-level rate limiter is in-memory/global; isolate each test so
    request counts from one test don't trip the limit in another."""
    main_module.reset_rate_limit_state()
    yield
    main_module.reset_rate_limit_state()


def _make_rate_limit_error():
    return litellm.RateLimitError(
        message=(
            "litellm.RateLimitError: RateLimitError: GroqException - "
            '{"error":{"message":"Rate limit reached for model '
            '`llama-3.3-70b-versatile`","type":"tokens","code":"rate_limit_exceeded"}}'
        ),
        llm_provider="groq",
        model="groq/llama-3.3-70b-versatile",
    )


def test_analyze_returns_clean_429_on_rate_limit(monkeypatch):
    def raise_rate_limit(resume_text, job_description):
        raise _make_rate_limit_error()

    monkeypatch.setattr(main_module, "analyze_resume", raise_rate_limit)

    response = client.post(
        "/analyze",
        json={"resume_text": "some resume", "job_description": "some job description"},
    )

    assert response.status_code == 429
    assert response.json() == EXPECTED_RATE_LIMIT_BODY


def test_analyze_upload_returns_clean_429_on_rate_limit(monkeypatch):
    def raise_rate_limit(resume_text, job_description):
        raise _make_rate_limit_error()

    monkeypatch.setattr(main_module, "analyze_resume", raise_rate_limit)

    pdf_bytes = _build_minimal_pdf("Some resume text")
    response = client.post(
        "/analyze/upload",
        files={"resume_pdf": ("resume.pdf", pdf_bytes, "application/pdf")},
        data={"job_description": "some job description"},
    )

    assert response.status_code == 429
    assert response.json() == EXPECTED_RATE_LIMIT_BODY


def test_analyze_returns_sanitized_500_for_other_errors(monkeypatch):
    def raise_other_error(resume_text, job_description):
        raise RuntimeError("something else broke")

    monkeypatch.setattr(main_module, "analyze_resume", raise_other_error)

    response = client.post(
        "/analyze",
        json={"resume_text": "some resume", "job_description": "some job description"},
    )

    assert response.status_code == 500
    # Raw exception text must never reach the client - only the fixed,
    # generic message should be visible.
    assert "something else broke" not in response.text
    assert response.json()["detail"] == main_module.GENERIC_ERROR_DETAIL


def test_analyze_500_never_leaks_configured_secrets(monkeypatch):
    """Even if an internal exception happened to embed a secret value (e.g. a
    provider error echoing request details), it must never reach the client."""

    def raise_error_containing_secret(resume_text, job_description):
        raise RuntimeError(f"upstream call failed with key {config.GROQ_API_KEY or 'gsk_fakekeyfortest12345'}")

    monkeypatch.setattr(main_module, "analyze_resume", raise_error_containing_secret)

    response = client.post(
        "/analyze",
        json={"resume_text": "some resume", "job_description": "some job description"},
    )

    assert response.status_code == 500
    if config.GROQ_API_KEY:
        assert config.GROQ_API_KEY not in response.text
    assert "gsk_" not in response.text


def test_analyze_upload_rejects_non_pdf_file():
    response = client.post(
        "/analyze/upload",
        files={"resume_pdf": ("resume.pdf", b"not a real pdf file", "application/pdf")},
        data={"job_description": "some job description"},
    )

    assert response.status_code == 422
    assert "not a valid PDF" in response.json()["detail"]


def test_analyze_upload_rejects_corrupted_pdf_with_clean_422():
    # Valid magic bytes, but truncated/corrupt body - pypdf raises its own
    # internal error type here (not ValueError), which must still be caught
    # and turned into a clean 422 instead of an unhandled 500.
    response = client.post(
        "/analyze/upload",
        files={"resume_pdf": ("resume.pdf", b"%PDF-1.4\ncorrupted garbage", "application/pdf")},
        data={"job_description": "some job description"},
    )

    assert response.status_code == 422
    assert "Could not read the uploaded PDF" in response.json()["detail"]


def test_analyze_upload_rejects_oversized_file():
    oversized = b"%PDF-" + b"0" * (main_module.MAX_UPLOAD_BYTES + 1)

    response = client.post(
        "/analyze/upload",
        files={"resume_pdf": ("resume.pdf", oversized, "application/pdf")},
        data={"job_description": "some job description"},
    )

    assert response.status_code == 413


def test_analyze_upload_rejects_oversized_job_description():
    pdf_bytes = _build_minimal_pdf("Some resume text")
    too_long_job_description = "x" * 100_000

    response = client.post(
        "/analyze/upload",
        files={"resume_pdf": ("resume.pdf", pdf_bytes, "application/pdf")},
        data={"job_description": too_long_job_description},
    )

    assert response.status_code == 422


def test_analyze_rejects_oversized_resume_text():
    response = client.post(
        "/analyze",
        json={"resume_text": "x" * 100_000, "job_description": "some job description"},
    )

    assert response.status_code == 422


def test_error_responses_still_carry_cors_header_for_allowed_origin():
    """Regression test: an error that previously slipped past our own
    try/except (e.g. a corrupted PDF) used to become an unhandled exception
    that bypassed CORSMiddleware, so the browser saw a CORS failure instead
    of the real 4xx/5xx. The global exception handler + explicit PDF error
    handling fix this."""
    response = client.post(
        "/analyze/upload",
        files={"resume_pdf": ("resume.pdf", b"not a real pdf file", "application/pdf")},
        data={"job_description": "some job description"},
        headers={"Origin": VERCEL_ORIGIN},
    )

    assert response.status_code == 422
    assert response.headers.get("access-control-allow-origin") == VERCEL_ORIGIN


def test_unhandled_exception_still_gets_cors_header(monkeypatch):
    def raise_other_error(resume_text, job_description):
        raise RuntimeError("something else broke")

    monkeypatch.setattr(main_module, "analyze_resume", raise_other_error)

    response = client.post(
        "/analyze",
        json={"resume_text": "some resume", "job_description": "some job description"},
        headers={"Origin": VERCEL_ORIGIN},
    )

    assert response.status_code == 500
    assert response.headers.get("access-control-allow-origin") == VERCEL_ORIGIN


def test_rate_limit_blocks_excessive_requests_from_same_client(monkeypatch):
    def fake_analyze(resume_text, job_description):
        return main_module.ResumeAnalysisResponse(
            match_score=50,
            summary="ok",
            strengths=[],
            gaps=[],
            resume_improvement_suggestions=[],
            tailored_bullet_points=[],
            interview_questions=[],
            recommended_keywords=[],
        )

    monkeypatch.setattr(main_module, "analyze_resume", fake_analyze)

    payload = {"resume_text": "some resume", "job_description": "some job description"}

    for _ in range(main_module.RATE_LIMIT_MAX_REQUESTS):
        response = client.post("/analyze", json=payload)
        assert response.status_code == 200

    blocked_response = client.post("/analyze", json=payload)

    assert blocked_response.status_code == 429
