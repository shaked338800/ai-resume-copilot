"""Tests for the startup configuration warnings in app/config.py."""
from app import config


def _write_env(tmp_path, content: str) -> str:
    path = tmp_path / ".env"
    path.write_text(content)
    return str(path)


def test_startup_warnings_flags_misspelled_variable(tmp_path, monkeypatch):
    env_path = _write_env(tmp_path, "GROQ_API_KEY=gsk_secretvalue123\nMMODEL_NAME=groq/openai/gpt-oss-120b\n")
    monkeypatch.setattr(config, "DOTENV_PATH", env_path)

    warnings = config.startup_warnings()

    assert any("MMODEL_NAME" in w for w in warnings)
    # Names only - the warning must never include a value from .env.
    assert not any("gsk_secretvalue123" in w for w in warnings)
    assert not any("gpt-oss-120b" in w and "MMODEL_NAME" in w for w in warnings)


def test_startup_warnings_flags_missing_provider_key(monkeypatch):
    monkeypatch.setattr(config, "DOTENV_PATH", "")
    monkeypatch.setattr(config, "MODEL_NAME", "groq/openai/gpt-oss-120b")
    monkeypatch.setattr(config, "GROQ_API_KEY", "")
    monkeypatch.setattr(config, "GEMINI_API_KEY", "set")

    warnings = config.startup_warnings()

    assert warnings == [
        "MODEL_NAME=groq/openai/gpt-oss-120b uses provider 'groq' but GROQ_API_KEY is not set."
    ]


def test_startup_warnings_empty_for_valid_config(tmp_path, monkeypatch):
    env_path = _write_env(tmp_path, "GROQ_API_KEY=x\nMODEL_NAME=groq/openai/gpt-oss-120b\nGEMINI_API_KEY=y\n")
    monkeypatch.setattr(config, "DOTENV_PATH", env_path)
    monkeypatch.setattr(config, "MODEL_NAME", "groq/openai/gpt-oss-120b")
    monkeypatch.setattr(config, "EMBEDDING_MODEL", "gemini/gemini-embedding-001")
    monkeypatch.setattr(config, "GROQ_API_KEY", "x")
    monkeypatch.setattr(config, "GEMINI_API_KEY", "y")

    assert config.startup_warnings() == []
