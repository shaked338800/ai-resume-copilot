"""
Loads environment variables and exposes them as simple module-level settings.
Keeping this as plain module attributes (not a class) is enough for an MVP.
"""
import os

from dotenv import load_dotenv

load_dotenv()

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

LANGFUSE_PUBLIC_KEY = os.getenv("LANGFUSE_PUBLIC_KEY", "")
LANGFUSE_SECRET_KEY = os.getenv("LANGFUSE_SECRET_KEY", "")
LANGFUSE_HOST = os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com")

# Tracing is opt-in: only enabled when both Langfuse keys are actually set.
# This lets the app run (and be tested) with zero Langfuse setup.
LANGFUSE_ENABLED = bool(LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY)
