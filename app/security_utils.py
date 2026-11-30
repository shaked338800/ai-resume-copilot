"""Keeps secrets out of logs and client-facing error messages.

Provider errors and LLM output are not trusted to be free of request/config
details, so anything derived from them gets scrubbed before it's logged or
returned to a client.
"""
import re

from app import config

_KNOWN_SECRETS = [
    value
    for value in (
        config.GROQ_API_KEY,
        config.GEMINI_API_KEY,
        config.LANGFUSE_SECRET_KEY,
        config.LANGFUSE_PUBLIC_KEY,
    )
    if value
]

_SECRET_PATTERNS = [
    re.compile(r"gsk_[A-Za-z0-9_-]{10,}"),
    # Google/Gemini API keys come in two formats: the classic "AIza..." key
    # and the newer "AQ." key issued by Google AI Studio.
    re.compile(r"AIza[A-Za-z0-9_-]{20,}"),
    re.compile(r"\bAQ\.[A-Za-z0-9_-]{20,}"),
    # Gemini's REST API takes the key as a "?key=..." query parameter, which
    # can surface in error messages that echo the request URL.
    re.compile(r"(?<=[?&]key=)[^&\s\"']+"),
    re.compile(r"Bearer\s+[A-Za-z0-9\-_.]{10,}", re.IGNORECASE),
    re.compile(r"(api[_-]?key|authorization)\s*[:=]\s*\S+", re.IGNORECASE),
]

REDACTED = "[REDACTED]"


def redact_secrets(text: str) -> str:
    """Replaces any configured secret value, or anything shaped like an API
    key/bearer token, with a placeholder."""
    if not text:
        return text

    redacted = text
    for secret in _KNOWN_SECRETS:
        redacted = redacted.replace(secret, REDACTED)
    for pattern in _SECRET_PATTERNS:
        redacted = pattern.sub(REDACTED, redacted)
    return redacted


def truncate(text: str, limit: int = 500) -> str:
    """Caps how much untrusted/model-generated text ends up in a log line."""
    if text is None:
        return text
    if len(text) <= limit:
        return text
    return text[:limit] + f"... [truncated, {len(text)} chars total]"
