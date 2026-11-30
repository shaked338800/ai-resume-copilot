"""Tests for the secret-redaction/log-truncation helpers used to keep API
keys and oversized untrusted content out of logs and error messages."""
from app.security_utils import redact_secrets, truncate


def test_redact_secrets_removes_groq_style_key():
    text = "call failed for key gsk_abcdefghijklmnopqrstuvwxyz123456"

    redacted = redact_secrets(text)

    assert "gsk_" not in redacted
    assert "[REDACTED]" in redacted


def test_redact_secrets_removes_bearer_token():
    text = "request sent with header Authorization: Bearer abcdef1234567890.xyz"

    redacted = redact_secrets(text)

    assert "abcdef1234567890" not in redacted


def test_redact_secrets_removes_configured_key_value(monkeypatch):
    from app import security_utils

    monkeypatch.setattr(security_utils, "_KNOWN_SECRETS", ["super-secret-value-123"])

    redacted = security_utils.redact_secrets("error: super-secret-value-123 was rejected")

    assert "super-secret-value-123" not in redacted


def test_redact_secrets_handles_empty_string():
    assert redact_secrets("") == ""
    assert redact_secrets(None) is None


def test_truncate_caps_long_text():
    long_text = "a" * 10_000

    result = truncate(long_text, limit=500)

    assert len(result) < len(long_text)
    assert result.startswith("a" * 500)
    assert "truncated" in result


def test_truncate_leaves_short_text_unchanged():
    assert truncate("short text", limit=500) == "short text"


def test_redact_secrets_removes_classic_gemini_key():
    text = "embedding failed for key AIzaSyA1b2C3d4E5f6G7h8I9j0KlMnOpQrStUv"

    redacted = redact_secrets(text)

    assert "AIza" not in redacted
    assert "[REDACTED]" in redacted


def test_redact_secrets_removes_new_ai_studio_gemini_key():
    key = "AQ.Ab8RN6IexampleOnlyNotARealKey0123456789abcdefABCDEF"
    text = f"GeminiException - API key not valid: {key}"

    redacted = redact_secrets(text)

    assert key not in redacted
    assert "AQ." not in redacted
    assert "[REDACTED]" in redacted


def test_redact_secrets_removes_key_query_parameter():
    text = (
        "POST https://generativelanguage.googleapis.com/v1beta/models/"
        "gemini-embedding-001:embedContent?key=some-unrecognized-key-value&alt=json failed"
    )

    redacted = redact_secrets(text)

    assert "some-unrecognized-key-value" not in redacted
    assert "?key=[REDACTED]&alt=json" in redacted


def test_redact_secrets_leaves_ordinary_text_alone():
    text = "Q&A about AQ.s and the monkey=business, requested 3580 tokens"

    assert redact_secrets(text) == text
