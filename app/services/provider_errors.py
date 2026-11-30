"""Classifies AI provider (LiteLLM) exceptions so the API can return an
accurate, safe message to the client and a useful, redacted diagnostic to the
server log.

LiteLLM normalizes exception *types* across providers, but not what each type
means: e.g. Groq reports an invalid API key as a BadRequestError with HTTP 401,
while Gemini reports it as an AuthenticationError. And rate-limit errors carry
no structured "per minute vs per day" field for vendor limits, so that has to
be read from the provider's message text.
"""
import math
import re
from dataclasses import dataclass
from enum import Enum

import litellm

from app import config
from app.security_utils import redact_secrets, truncate


class RateLimitKind(str, Enum):
    PER_MINUTE = "per_minute"  # temporary: clears within about a minute
    DAILY = "daily"  # daily quota exhausted: retrying soon won't help
    REQUEST_TOO_LARGE = "request_too_large"  # this single request exceeds a limit
    UNKNOWN = "unknown"  # provider didn't say which limit was hit


@dataclass(frozen=True)
class RateLimitInfo:
    kind: RateLimitKind
    retry_after_seconds: float | None


# Checked in this order: Groq's "request too large" message also mentions
# "per minute", so it must be recognized before the per-minute patterns.
_REQUEST_TOO_LARGE_RE = re.compile(r"request too large", re.IGNORECASE)
_DAILY_RE = re.compile(r"per[ _-]?day|\((?:TPD|RPD)\)", re.IGNORECASE)
_PER_MINUTE_RE = re.compile(r"per[ _-]?minute|\((?:TPM|RPM|ITPM|OTPM)\)", re.IGNORECASE)

# Groq: "Please try again in 19.4s" / "in 7m12.5s" / "in 450ms".
# Gemini: "Please retry in 33.5s".
_RETRY_IN_RE = re.compile(r"(?:try again|retry) in\s+([0-9hms.]+)", re.IGNORECASE)
_DURATION_PART_RE = re.compile(r"(\d+(?:\.\d+)?)(ms|h|m|s)")
_DURATION_UNIT_SECONDS = {"h": 3600, "m": 60, "s": 1, "ms": 0.001}


def _parse_duration_seconds(text: str) -> float | None:
    parts = _DURATION_PART_RE.findall(text)
    if not parts:
        return None
    return sum(float(value) * _DURATION_UNIT_SECONDS[unit] for value, unit in parts)


def _retry_after_from_headers(exc: Exception) -> float | None:
    response = getattr(exc, "response", None)
    headers = getattr(response, "headers", None)
    if not headers:
        return None
    value = headers.get("retry-after")
    try:
        return float(value) if value is not None else None
    except ValueError:
        return None


def classify_rate_limit(exc: Exception) -> RateLimitInfo:
    message = str(exc)

    if _REQUEST_TOO_LARGE_RE.search(message):
        return RateLimitInfo(RateLimitKind.REQUEST_TOO_LARGE, None)

    retry_after = _retry_after_from_headers(exc)
    if retry_after is None:
        match = _RETRY_IN_RE.search(message)
        if match:
            retry_after = _parse_duration_seconds(match.group(1))

    if _DAILY_RE.search(message):
        kind = RateLimitKind.DAILY
    elif _PER_MINUTE_RE.search(message):
        kind = RateLimitKind.PER_MINUTE
    else:
        kind = RateLimitKind.UNKNOWN

    return RateLimitInfo(kind, retry_after)


def _humanize_wait(seconds: float) -> str:
    if seconds < 60:
        return f"about {max(1, math.ceil(seconds))} seconds"
    if seconds < 3600:
        minutes = math.ceil(seconds / 60)
        return "about a minute" if minutes == 1 else f"about {minutes} minutes"
    hours = math.ceil(seconds / 3600)
    return "about an hour" if hours == 1 else f"about {hours} hours"


def rate_limit_response_body(info: RateLimitInfo) -> dict:
    """Client-facing body: keeps the {"error", "message"} shape the frontend
    already understands, plus a machine-readable "reason"."""
    if info.kind is RateLimitKind.PER_MINUTE:
        wait = _humanize_wait(info.retry_after_seconds) if info.retry_after_seconds else "about a minute"
        return {
            "error": "AI provider is busy.",
            "message": (
                "The free AI provider's per-minute usage limit was reached. "
                f"Please wait {wait} and try again."
            ),
            "reason": info.kind.value,
        }
    if info.kind is RateLimitKind.DAILY:
        when = f" in {_humanize_wait(info.retry_after_seconds)}" if info.retry_after_seconds else " later"
        return {
            "error": "Daily AI quota reached.",
            "message": (
                "The free AI provider's daily usage limit has been reached. "
                f"Please try again{when}."
            ),
            "reason": info.kind.value,
        }
    if info.kind is RateLimitKind.REQUEST_TOO_LARGE:
        return {
            "error": "Request too large for the AI provider.",
            "message": (
                "This resume and job description are too long for the AI "
                "provider's current limits. Try shortening the job description "
                "and analyzing again."
            ),
            "reason": info.kind.value,
        }
    return {
        "error": "AI rate limit reached.",
        "message": (
            "The AI provider is receiving too many requests right now. "
            "Please wait a minute and try again."
        ),
        "reason": info.kind.value,
    }


# --- Provider configuration errors (bad key, unknown/retired model) ----------

_CONFIG_ERROR_TYPES = (
    litellm.AuthenticationError,
    litellm.PermissionDeniedError,
    litellm.NotFoundError,
)
_CONFIG_STATUS_CODES = {401, 403, 404}
_CONFIG_ERROR_MARKERS = (
    "invalid_api_key",
    "api key not valid",
    "api_key_invalid",
    "model_not_found",
    "model_decommissioned",
    "has been decommissioned",
)

PROVIDER_CONFIG_ERROR_BODY = {
    "error": "AI service unavailable.",
    "message": "The AI service is temporarily unavailable. Please try again later.",
}


def is_provider_config_error(exc: Exception) -> bool:
    """True for errors that retrying won't fix because the server's own AI
    configuration (API key or model name) is wrong."""
    if isinstance(exc, litellm.RateLimitError):
        return False
    if isinstance(exc, _CONFIG_ERROR_TYPES):
        return True
    if isinstance(exc, litellm.BadRequestError):
        if getattr(exc, "status_code", None) in _CONFIG_STATUS_CODES:
            return True
        message = str(exc).lower()
        return any(marker in message for marker in _CONFIG_ERROR_MARKERS)
    return False


def _setting_for_model(model: str | None) -> str:
    """Which env var configures the model named in the error."""
    if model:
        for setting, value in (
            ("MODEL_NAME", config.MODEL_NAME),
            ("EMBEDDING_MODEL", config.EMBEDDING_MODEL),
        ):
            if value == model or value.endswith("/" + model):
                return setting
    return "MODEL_NAME / EMBEDDING_MODEL"


def describe_provider_config_error(exc: Exception) -> str:
    """Server-log diagnostic: names the provider, model, and the env var to
    check. Never includes key values (the provider message is redacted)."""
    provider = getattr(exc, "llm_provider", None) or "unknown"
    model = getattr(exc, "model", None)
    status = getattr(exc, "status_code", None)
    message = str(exc).lower()

    if status in (401, 403) or any(
        marker in message for marker in ("invalid_api_key", "api key not valid", "api_key_invalid")
    ):
        key_var = f"{provider.upper()}_API_KEY" if provider != "unknown" else "the provider API key"
        hint = f"API key was rejected or lacks access - check {key_var}"
    else:
        hint = (
            f"model is unavailable (unknown, retired, or not accessible with this key) "
            f"- check {_setting_for_model(model)}"
        )

    return (
        f"AI provider configuration error: {hint}. "
        f"provider={provider} model={model} status={status} "
        f"type={type(exc).__name__} detail={truncate(redact_secrets(str(exc)), 300)!r}"
    )
