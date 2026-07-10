"""Tests for the HTTP-level rate-limit handling in main.py."""
import litellm
from fastapi.testclient import TestClient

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


def test_analyze_still_returns_500_for_other_errors(monkeypatch):
    def raise_other_error(resume_text, job_description):
        raise RuntimeError("something else broke")

    monkeypatch.setattr(main_module, "analyze_resume", raise_other_error)

    response = client.post(
        "/analyze",
        json={"resume_text": "some resume", "job_description": "some job description"},
    )

    assert response.status_code == 500
    assert "something else broke" in response.json()["detail"]
