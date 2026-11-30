"""Tests for classifying AI provider (LiteLLM) errors: rate-limit kinds and
retry hints, and provider configuration errors (bad key / unknown model).

Error messages below mirror the real provider formats observed from Groq and
Gemini through LiteLLM.
"""
import httpx
import litellm
import pytest

from app import config
from app.services import provider_errors
from app.services.provider_errors import (
    RateLimitKind,
    classify_rate_limit,
    describe_provider_config_error,
    is_provider_config_error,
    rate_limit_response_body,
)

GROQ_TPM_MESSAGE = (
    "litellm.RateLimitError: RateLimitError: GroqException - "
    '{"error":{"message":"Rate limit reached for model `openai/gpt-oss-120b` in '
    "organization `org_test` service tier `on_demand` on tokens per minute (TPM): "
    "Limit 8000, Used 7009, Requested 3580. Please try again in 19.4175s. Need more "
    'tokens? Upgrade to Dev Tier today","type":"tokens","code":"rate_limit_exceeded"}}'
)
GROQ_TPD_MESSAGE = (
    "litellm.RateLimitError: RateLimitError: GroqException - "
    '{"error":{"message":"Rate limit reached for model `openai/gpt-oss-120b` in '
    "organization `org_test` service tier `on_demand` on tokens per day (TPD): "
    "Limit 200000, Used 199500, Requested 1500. Please try again in 7m12.5s.\","
    '"type":"tokens","code":"rate_limit_exceeded"}}'
)
GROQ_RPD_MESSAGE = (
    "GroqException - Rate limit reached for model `openai/gpt-oss-120b` on "
    "requests per day (RPD): Limit 1000, Used 1000, Requested 1. Please try again in 1h2m."
)
GROQ_REQUEST_TOO_LARGE_MESSAGE = (
    "litellm.RateLimitError: RateLimitError: GroqException - "
    '{"error":{"message":"Request too large for model `qwen/qwen3.8-27b` in '
    "organization `org_test` service tier `on_demand` on output tokens per minute "
    "(OTPM): Limit 1000, Requested 1425. The request's expected output tokens exceed "
    'the enforced limit; reduce max_tokens","type":"tokens"}}'
)
GEMINI_PER_MINUTE_MESSAGE = (
    "litellm.RateLimitError: GeminiException - Quota exceeded for metric: "
    "generativelanguage.googleapis.com/embed_content_free_tier_requests, limit: 100 "
    "quotaId: EmbedContentRequestsPerMinutePerProjectPerModel-FreeTier. Please retry in 33.5s."
)
GEMINI_PER_DAY_MESSAGE = (
    "litellm.RateLimitError: GeminiException - Quota exceeded for metric: "
    "generativelanguage.googleapis.com/embed_content_free_tier_requests "
    "quotaId: EmbedContentRequestsPerDayPerProjectPerModel-FreeTier"
)


def _rate_limit_error(message: str, provider: str = "groq") -> litellm.RateLimitError:
    return litellm.RateLimitError(message=message, llm_provider=provider, model="test-model")


# --- rate-limit classification -------------------------------------------------


@pytest.mark.parametrize(
    "message, expected_kind, expected_retry_after",
    [
        (GROQ_TPM_MESSAGE, RateLimitKind.PER_MINUTE, 19.4175),
        (GROQ_TPD_MESSAGE, RateLimitKind.DAILY, 7 * 60 + 12.5),
        (GROQ_RPD_MESSAGE, RateLimitKind.DAILY, 3600 + 2 * 60),
        (GROQ_REQUEST_TOO_LARGE_MESSAGE, RateLimitKind.REQUEST_TOO_LARGE, None),
        (GEMINI_PER_MINUTE_MESSAGE, RateLimitKind.PER_MINUTE, 33.5),
        (GEMINI_PER_DAY_MESSAGE, RateLimitKind.DAILY, None),
        ("Rate limit reached, slow down", RateLimitKind.UNKNOWN, None),
    ],
)
def test_classify_rate_limit(message, expected_kind, expected_retry_after):
    info = classify_rate_limit(_rate_limit_error(message))

    assert info.kind is expected_kind
    assert info.retry_after_seconds == pytest.approx(expected_retry_after)


def test_classify_rate_limit_parses_millisecond_retry_hint():
    info = classify_rate_limit(
        _rate_limit_error("on requests per minute (RPM): Limit 30. Please try again in 450ms.")
    )

    assert info.kind is RateLimitKind.PER_MINUTE
    assert info.retry_after_seconds == pytest.approx(0.45)


def test_classify_rate_limit_prefers_retry_after_header():
    response = httpx.Response(
        429,
        headers={"retry-after": "42"},
        request=httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions"),
    )
    exc = litellm.RateLimitError(
        message=GROQ_TPM_MESSAGE, llm_provider="groq", model="test-model", response=response
    )

    assert classify_rate_limit(exc).retry_after_seconds == 42


def test_per_minute_body_tells_user_how_long_to_wait():
    body = rate_limit_response_body(classify_rate_limit(_rate_limit_error(GROQ_TPM_MESSAGE)))

    assert body["reason"] == "per_minute"
    assert "per-minute" in body["message"]
    assert "about 20 seconds" in body["message"]
    assert "daily" not in body["message"].lower()


def test_daily_body_says_daily_and_not_a_few_minutes():
    body = rate_limit_response_body(classify_rate_limit(_rate_limit_error(GROQ_TPD_MESSAGE)))

    assert body["reason"] == "daily"
    assert body["error"] == "Daily AI quota reached."
    assert "daily" in body["message"]
    assert "about 8 minutes" in body["message"]


def test_daily_body_without_retry_hint_says_later():
    body = rate_limit_response_body(classify_rate_limit(_rate_limit_error(GEMINI_PER_DAY_MESSAGE)))

    assert body["message"].endswith("Please try again later.")


def test_request_too_large_body_suggests_shortening_input():
    body = rate_limit_response_body(
        classify_rate_limit(_rate_limit_error(GROQ_REQUEST_TOO_LARGE_MESSAGE))
    )

    assert body["reason"] == "request_too_large"
    assert "shortening" in body["message"]


def test_unknown_rate_limit_body_makes_no_daily_claim():
    body = rate_limit_response_body(classify_rate_limit(_rate_limit_error("Too many requests")))

    assert body["reason"] == "unknown"
    assert "daily" not in body["message"].lower()


def test_rate_limit_bodies_never_echo_provider_details():
    for message in (GROQ_TPM_MESSAGE, GROQ_TPD_MESSAGE, GROQ_REQUEST_TOO_LARGE_MESSAGE):
        body = rate_limit_response_body(classify_rate_limit(_rate_limit_error(message)))
        text = str(body)
        assert "org_test" not in text
        assert "gpt-oss" not in text
        assert "qwen" not in text


# --- provider configuration errors --------------------------------------------


def _groq_invalid_key_error() -> litellm.BadRequestError:
    # Groq reports an invalid key as BadRequestError carrying HTTP 401.
    response = httpx.Response(
        401, request=httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
    )
    return litellm.BadRequestError(
        message='GroqException - {"error":{"message":"Invalid API Key","code":"invalid_api_key"}}',
        model="openai/gpt-oss-120b",
        llm_provider="groq",
        response=response,
    )


def _gemini_invalid_key_error() -> litellm.AuthenticationError:
    return litellm.AuthenticationError(
        message="GeminiException - API key not valid. Please pass a valid API key.",
        llm_provider="gemini",
        model="gemini-embedding-001",
    )


def _groq_model_not_found_error() -> litellm.NotFoundError:
    return litellm.NotFoundError(
        message=(
            'GroqException - {"error":{"message":"The model `llama-3.3-70b-versatile` does '
            'not exist or you do not have access to it.","code":"model_not_found"}}'
        ),
        model="llama-3.3-70b-versatile",
        llm_provider="groq",
    )


def _groq_model_decommissioned_error() -> litellm.BadRequestError:
    return litellm.BadRequestError(
        message=(
            'GroqException - {"error":{"message":"The model `old-model` has been '
            'decommissioned","code":"model_decommissioned"}}'
        ),
        model="old-model",
        llm_provider="groq",
    )


@pytest.mark.parametrize(
    "make_error",
    [
        _groq_invalid_key_error,
        _gemini_invalid_key_error,
        _groq_model_not_found_error,
        _groq_model_decommissioned_error,
    ],
)
def test_is_provider_config_error_true_for_key_and_model_problems(make_error):
    assert is_provider_config_error(make_error()) is True


def test_is_provider_config_error_false_for_other_errors():
    assert is_provider_config_error(_rate_limit_error(GROQ_TPM_MESSAGE)) is False
    assert is_provider_config_error(RuntimeError("boom")) is False
    # tool_use_failed is a transient model-output problem, not configuration.
    assert (
        is_provider_config_error(
            litellm.BadRequestError(
                message='{"error":{"code":"tool_use_failed"}}', model="m", llm_provider="groq"
            )
        )
        is False
    )


def test_describe_config_error_points_at_api_key_var_for_groq_bad_key():
    description = describe_provider_config_error(_groq_invalid_key_error())

    assert "GROQ_API_KEY" in description
    assert "provider=groq" in description
    assert "status=401" in description


def test_describe_config_error_points_at_api_key_var_for_gemini_bad_key():
    description = describe_provider_config_error(_gemini_invalid_key_error())

    assert "GEMINI_API_KEY" in description


def test_describe_config_error_points_at_model_setting(monkeypatch):
    monkeypatch.setattr(config, "MODEL_NAME", "groq/llama-3.3-70b-versatile")

    description = describe_provider_config_error(_groq_model_not_found_error())

    assert "check MODEL_NAME" in description
    assert "model=llama-3.3-70b-versatile" in description


def test_describe_config_error_points_at_embedding_setting(monkeypatch):
    monkeypatch.setattr(config, "EMBEDDING_MODEL", "gemini/text-embedding-999")
    exc = litellm.NotFoundError(
        message="GeminiException - models/text-embedding-999 is not found",
        model="text-embedding-999",
        llm_provider="gemini",
    )

    assert "check EMBEDDING_MODEL" in describe_provider_config_error(exc)


def test_describe_config_error_redacts_key_values(monkeypatch):
    fake_key = "gsk_" + "a" * 40
    exc = litellm.BadRequestError(
        message=f"Invalid API Key {fake_key}",
        model="m",
        llm_provider="groq",
        response=httpx.Response(401, request=httpx.Request("POST", "https://api.groq.com")),
    )

    assert fake_key not in describe_provider_config_error(exc)


def test_provider_config_error_body_is_generic():
    text = str(provider_errors.PROVIDER_CONFIG_ERROR_BODY).lower()

    for sensitive in ("api key", "groq", "gemini", "model"):
        assert sensitive not in text
