"""Tests for the HTTP-level error handling, security hardening, and abuse
protection in main.py: rate limiting, sanitized error messages, upload
validation, and CORS on error paths."""
import httpx
import pytest
import litellm
from fastapi.testclient import TestClient

from app import config
from app import main as main_module
from app.main import app
from tests.test_pdf_service import _build_minimal_pdf
from tests.test_provider_errors import GROQ_TPD_MESSAGE, GROQ_TPM_MESSAGE

client = TestClient(app)

VERCEL_ORIGIN = "https://ai-resume-copilot-six.vercel.app"


@pytest.fixture(autouse=True)
def _reset_rate_limiter():
    """The app-level rate limiter is in-memory/global; isolate each test so
    request counts from one test don't trip the limit in another."""
    main_module.reset_rate_limit_state()
    yield
    main_module.reset_rate_limit_state()


def _make_rate_limit_error(message: str = GROQ_TPM_MESSAGE):
    return litellm.RateLimitError(
        message=message,
        llm_provider="groq",
        model="groq/openai/gpt-oss-120b",
    )


def test_analyze_returns_clean_429_on_rate_limit(monkeypatch):
    def raise_rate_limit(resume_text, job_description, **kwargs):
        raise _make_rate_limit_error()

    monkeypatch.setattr(main_module, "analyze_resume", raise_rate_limit)

    response = client.post(
        "/analyze",
        json={"resume_text": "some resume", "job_description": "some job description"},
    )

    assert response.status_code == 429
    assert response.json()["reason"] == "per_minute"
    assert "Please wait about 20 seconds" in response.json()["message"]
    assert response.headers.get("retry-after") == "20"


def test_analyze_upload_returns_clean_429_on_rate_limit(monkeypatch):
    def raise_rate_limit(resume_text, job_description, **kwargs):
        raise _make_rate_limit_error()

    monkeypatch.setattr(main_module, "analyze_resume", raise_rate_limit)

    pdf_bytes = _build_minimal_pdf("Some resume text")
    response = client.post(
        "/analyze/upload",
        files={"resume_pdf": ("resume.pdf", pdf_bytes, "application/pdf")},
        data={"job_description": "some job description"},
    )

    assert response.status_code == 429
    assert response.json()["reason"] == "per_minute"
    assert "Please wait about 20 seconds" in response.json()["message"]
    assert response.headers.get("retry-after") == "20"


def test_analyze_returns_daily_quota_message_for_daily_limit(monkeypatch):
    def raise_daily_limit(resume_text, job_description, **kwargs):
        raise _make_rate_limit_error(GROQ_TPD_MESSAGE)

    monkeypatch.setattr(main_module, "analyze_resume", raise_daily_limit)

    response = client.post(
        "/analyze",
        json={"resume_text": "some resume", "job_description": "some job description"},
    )

    assert response.status_code == 429
    body = response.json()
    assert body["reason"] == "daily"
    assert body["error"] == "Daily AI quota reached."
    # Provider internals (org id, model) must not be echoed to the client.
    assert "org_test" not in response.text
    assert "gpt-oss" not in response.text


def test_rate_limit_without_retry_hint_has_no_retry_after_header(monkeypatch):
    def raise_unknown_limit(resume_text, job_description, **kwargs):
        raise _make_rate_limit_error("Too many requests")

    monkeypatch.setattr(main_module, "analyze_resume", raise_unknown_limit)

    response = client.post(
        "/analyze",
        json={"resume_text": "some resume", "job_description": "some job description"},
    )

    assert response.status_code == 429
    assert response.json()["reason"] == "unknown"
    assert "retry-after" not in response.headers


def _groq_invalid_key_error():
    return litellm.BadRequestError(
        message='GroqException - {"error":{"message":"Invalid API Key","code":"invalid_api_key"}}',
        model="openai/gpt-oss-120b",
        llm_provider="groq",
        response=httpx.Response(
            401, request=httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
        ),
    )


def _groq_model_not_found_error():
    return litellm.NotFoundError(
        message=(
            'GroqException - {"error":{"message":"The model `retired-model` does not '
            'exist or you do not have access to it.","code":"model_not_found"}}'
        ),
        model="retired-model",
        llm_provider="groq",
    )


@pytest.mark.parametrize("make_error", [_groq_invalid_key_error, _groq_model_not_found_error])
def test_provider_config_error_returns_generic_503(monkeypatch, make_error):
    def raise_config_error(resume_text, job_description, **kwargs):
        raise make_error()

    monkeypatch.setattr(main_module, "analyze_resume", raise_config_error)

    response = client.post(
        "/analyze",
        json={"resume_text": "some resume", "job_description": "some job description"},
        headers={"Origin": VERCEL_ORIGIN},
    )

    assert response.status_code == 503
    assert response.json() == main_module.PROVIDER_CONFIG_ERROR_BODY
    assert response.headers.get("access-control-allow-origin") == VERCEL_ORIGIN
    for leaked in ("Invalid API Key", "retired-model", "groq", "GROQ_API_KEY"):
        assert leaked not in response.text


def test_provider_config_error_logs_actionable_diagnostic(monkeypatch, caplog):
    def raise_config_error(resume_text, job_description, **kwargs):
        raise _groq_invalid_key_error()

    monkeypatch.setattr(main_module, "analyze_resume", raise_config_error)

    pdf_bytes = _build_minimal_pdf("Some resume text")
    with caplog.at_level("ERROR", logger="app.main"):
        response = client.post(
            "/analyze/upload",
            files={"resume_pdf": ("resume.pdf", pdf_bytes, "application/pdf")},
            data={"job_description": "some job description"},
        )

    assert response.status_code == 503
    log_text = caplog.text
    assert "AI provider configuration error" in log_text
    assert "GROQ_API_KEY" in log_text
    assert "/analyze/upload" in log_text


def test_analyze_returns_sanitized_500_for_other_errors(monkeypatch):
    def raise_other_error(resume_text, job_description, **kwargs):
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

    def raise_error_containing_secret(resume_text, job_description, **kwargs):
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
    def raise_other_error(resume_text, job_description, **kwargs):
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
    def fake_analyze(resume_text, job_description, **kwargs):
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


# --- Phase 2A: extracted-text limit and additive response fields ---------------


def _fake_result(**overrides):
    fields = dict(
        match_score=50,
        summary="A reasonably detailed summary of fit.",
        strengths=["Python"],
        gaps=[],
        resume_improvement_suggestions=[],
        tailored_bullet_points=[],
        interview_questions=[],
        recommended_keywords=[],
    )
    fields.update(overrides)
    return main_module.ResumeAnalysisResult(**fields)


def test_upload_rejects_extracted_text_over_resume_limit(monkeypatch):
    called = []
    monkeypatch.setattr(
        main_module, "extract_text_from_pdf", lambda data: "x" * (main_module.MAX_RESUME_TEXT_LENGTH + 1)
    )
    monkeypatch.setattr(main_module, "analyze_resume", lambda *a, **kw: called.append(a))

    response = client.post(
        "/analyze/upload",
        files={"resume_pdf": ("resume.pdf", _build_minimal_pdf("x"), "application/pdf")},
        data={"job_description": "some job description"},
    )

    assert response.status_code == 422
    assert "too much text" in response.json()["detail"]
    assert "20,000" in response.json()["detail"]
    assert called == []  # no AI call for oversized documents


def test_upload_accepts_extracted_text_at_resume_limit(monkeypatch):
    monkeypatch.setattr(
        main_module, "extract_text_from_pdf", lambda data: "x" * main_module.MAX_RESUME_TEXT_LENGTH
    )
    monkeypatch.setattr(main_module, "analyze_resume", lambda *a, **kw: _fake_result())

    response = client.post(
        "/analyze/upload",
        files={"resume_pdf": ("resume.pdf", _build_minimal_pdf("x"), "application/pdf")},
        data={"job_description": "some job description"},
    )

    assert response.status_code == 200


def test_pasted_text_endpoint_uses_same_limit():
    at_limit = client.post(
        "/analyze",
        json={"resume_text": "x" * (main_module.MAX_RESUME_TEXT_LENGTH + 1), "job_description": "jd"},
    )
    assert at_limit.status_code == 422


def test_response_keeps_original_fields_and_adds_new_ones(monkeypatch):
    monkeypatch.setattr(
        main_module,
        "analyze_resume",
        lambda *a, **kw: _fake_result(
            tailored_bullet_points=["Built FastAPI services."],
            tailored_bullet_details=[
                {"bullet": "Built FastAPI services.", "evidence": "Built FastAPI microservices"}
            ],
            removed_unsupported_items=2,
            prompt_injection_suspected=True,
        ),
    )

    body = client.post(
        "/analyze", json={"resume_text": "some resume", "job_description": "some jd"}
    ).json()

    # Existing frontend contract: same keys, bullets still plain strings.
    for key in (
        "match_score", "summary", "strengths", "gaps", "resume_improvement_suggestions",
        "tailored_bullet_points", "interview_questions", "recommended_keywords",
    ):
        assert key in body
    assert body["tailored_bullet_points"] == ["Built FastAPI services."]
    assert body["tailored_bullet_details"][0]["evidence"] == "Built FastAPI microservices"
    assert body["removed_unsupported_items"] == 2
    assert body["prompt_injection_suspected"] is True
