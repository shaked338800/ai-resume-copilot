"""
Loads environment variables and exposes them as simple module-level settings.
Keeping this as plain module attributes (not a class) is enough for an MVP.
"""
import os

from dotenv import dotenv_values, find_dotenv, load_dotenv

DOTENV_PATH = find_dotenv()
load_dotenv(DOTENV_PATH)

# Free-tier defaults: Groq for chat/agent completions (fast, OpenAI-compatible,
# no credit card), Gemini for embeddings (Groq has no embeddings endpoint).
# LiteLLM reads GROQ_API_KEY / GEMINI_API_KEY from the environment itself based
# on the "groq/" / "gemini/" model prefix, so nothing else needs to change to
# swap providers - just these two values.
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
# groq/llama-3.3-70b-versatile was retired by Groq; gpt-oss-120b supports tool
# calling and fits the free tier's per-minute output-token limit.
MODEL_NAME = os.getenv("MODEL_NAME", "groq/openai/gpt-oss-120b")

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "gemini/gemini-embedding-001")

# Explicit generation/transport limits for every LLM call (not env-driven on
# purpose: they're part of the app's tested behavior, not deployment config).
# Low temperature reduces run-to-run variation; it does not make output
# deterministic. MAX_OUTPUT_TOKENS bounds cost per call - reasoning models
# (e.g. gpt-oss) spend part of it on hidden reasoning, so it's generous.
LLM_TEMPERATURE = 0.2
LLM_MAX_OUTPUT_TOKENS = 4096
LLM_TIMEOUT_SECONDS = 45
EMBEDDING_TIMEOUT_SECONDS = 20
# Extra attempts after a transient failure (timeout, connection error, 5xx).
# Rate-limit and configuration errors are never retried.
LLM_TRANSIENT_RETRIES = 1

LANGFUSE_PUBLIC_KEY = os.getenv("LANGFUSE_PUBLIC_KEY", "")
LANGFUSE_SECRET_KEY = os.getenv("LANGFUSE_SECRET_KEY", "")
LANGFUSE_HOST = os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com")

# Tracing is opt-in: only enabled when both Langfuse keys are actually set.
# This lets the app run (and be tested) with zero Langfuse setup.
LANGFUSE_ENABLED = bool(LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY)

KNOWN_ENV_VARS = {
    "GROQ_API_KEY",
    "MODEL_NAME",
    "GEMINI_API_KEY",
    "EMBEDDING_MODEL",
    "LANGFUSE_PUBLIC_KEY",
    "LANGFUSE_SECRET_KEY",
    "LANGFUSE_HOST",
}

# Env var that holds the API key for each provider prefix LiteLLM routes on.
_PROVIDER_KEY_VARS = {"groq": "GROQ_API_KEY", "gemini": "GEMINI_API_KEY"}


def startup_warnings() -> list[str]:
    """Configuration problems worth flagging at startup. Mentions variable and
    model names only - never values of keys."""
    warnings = []

    # A misspelled variable (e.g. "MMODEL_NAME") is silently ignored and the
    # default is used instead - flag names in .env this app doesn't read.
    if DOTENV_PATH:
        unknown = sorted(set(dotenv_values(DOTENV_PATH)) - KNOWN_ENV_VARS)
        if unknown:
            warnings.append(
                f"Unrecognized variable(s) in .env (typo?): {', '.join(unknown)}. "
                f"Expected names: {', '.join(sorted(KNOWN_ENV_VARS))}."
            )

    keys = {"GROQ_API_KEY": GROQ_API_KEY, "GEMINI_API_KEY": GEMINI_API_KEY}
    for setting, model in (("MODEL_NAME", MODEL_NAME), ("EMBEDDING_MODEL", EMBEDDING_MODEL)):
        provider = model.split("/", 1)[0]
        key_var = _PROVIDER_KEY_VARS.get(provider)
        if key_var and not keys[key_var]:
            warnings.append(f"{setting}={model} uses provider '{provider}' but {key_var} is not set.")

    return warnings
