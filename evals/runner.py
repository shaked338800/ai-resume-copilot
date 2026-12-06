"""Runs evaluation cases against the real analysis pipeline.

- Calls app.services.ai_service.analyze_resume exactly as the API does; the
  only thing added is instrumentation (wrapping LiteLLM calls to count tokens
  and calls, and recording grounding removal reasons). No behavior changes.
- Paces requests under a tokens-per-minute budget (Groq's free tier).
- Records ok / failed / rate-limited attempts separately; a daily-quota or
  provider-configuration error stops the run instead of burning attempts.
"""
import datetime as dt
import platform
import re
import subprocess
import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from evals.checks import evaluate_output
from evals.dataset import Case

EVAL_FORMAT_VERSION = 1
REPO_ROOT = Path(__file__).resolve().parent.parent
_ORG_ID_RE = re.compile(r"org_[A-Za-z0-9]+")


@dataclass
class UsageRecorder:
    prompt_tokens: int = 0
    completion_tokens: int = 0
    llm_calls: int = 0
    embedding_calls: int = 0
    grounding_reasons: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        return {
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "total_tokens": self.prompt_tokens + self.completion_tokens,
            "llm_calls": self.llm_calls,
            "embedding_calls": self.embedding_calls,
        }


class TokenPacer:
    """Sliding 60-second token budget. Before each request, waits until the
    tokens used in the last window plus the expected cost fit the budget."""

    def __init__(self, budget: int, estimate: int, clock=time.monotonic, sleep=time.sleep, window=60.0):
        self.budget, self.estimate, self.window = budget, estimate, window
        self.clock, self.sleep = clock, sleep
        self.history: deque[tuple[float, int]] = deque()
        self.total_waited = 0.0

    def _used(self, now: float) -> int:
        while self.history and now - self.history[0][0] >= self.window:
            self.history.popleft()
        return sum(tokens for _, tokens in self.history)

    def wait_for_capacity(self) -> float:
        waited = 0.0
        while self.history and self._used(self.clock()) + self.estimate > self.budget:
            delay = self.window - (self.clock() - self.history[0][0]) + 0.5
            self.sleep(max(delay, 0.5))
            waited += max(delay, 0.5)
        self.total_waited += waited
        return waited

    def record(self, tokens: int) -> None:
        self.history.append((self.clock(), tokens))


DEFAULT_REFERENCE_DATE = dt.date(2026, 11, 25)


def real_analyze(
    case: Case,
    recorder: UsageRecorder,
    reference_date: dt.date = DEFAULT_REFERENCE_DATE,
    output_language: str = "en",
) -> dict:
    """Runs the production pipeline with LiteLLM calls instrumented, using a
    fixed reference date so experience calculations are reproducible.
    output_language is passed through exactly as the API does."""
    import litellm

    from app.services import ai_service

    original_completion, original_embedding = litellm.completion, litellm.embedding
    original_ground = ai_service.ground_analysis

    def completion(**kwargs):
        response = original_completion(**kwargs)
        recorder.llm_calls += 1
        usage = getattr(response, "usage", None)
        if usage is not None:
            recorder.prompt_tokens += usage.prompt_tokens or 0
            recorder.completion_tokens += usage.completion_tokens or 0
        return response

    def embedding(**kwargs):
        recorder.embedding_calls += 1
        return original_embedding(**kwargs)

    def ground(*args, **kwargs):
        result, report = original_ground(*args, **kwargs)
        recorder.grounding_reasons = dict(report.reasons)
        return result, report

    litellm.completion, litellm.embedding = completion, embedding
    ai_service.ground_analysis = ground
    try:
        result = ai_service.analyze_resume(
            case.resume, case.job_description, reference_date=reference_date, output_language=output_language
        )
    finally:
        litellm.completion, litellm.embedding = original_completion, original_embedding
        ai_service.ground_analysis = original_ground
    return result.model_dump()


def _safe_error(exc: Exception) -> str:
    from app.security_utils import redact_secrets, truncate

    detail = getattr(exc, "detail", None) or str(exc)
    return truncate(_ORG_ID_RE.sub("org_[redacted]", redact_secrets(str(detail))), 300)


def _error_type(exc: Exception) -> str:
    status = getattr(exc, "status_code", None)
    return f"{type(exc).__name__}:{status}" if status else type(exc).__name__


def run_cases(
    cases: list[Case],
    repetitions: int = 1,
    analyze: Callable[[Case, UsageRecorder], dict] = real_analyze,
    pacer: TokenPacer | None = None,
    max_rate_limit_retries: int = 1,
    sleep: Callable[[float], None] = time.sleep,
    log: Callable[[str], None] = print,
) -> tuple[list[dict], str | None]:
    """Returns (attempt records, abort reason or None)."""
    import litellm

    from app.services.provider_errors import (
        RateLimitKind,
        classify_rate_limit,
        is_provider_config_error,
    )

    attempts: list[dict] = []
    for repetition in range(1, repetitions + 1):
        for case in cases:
            for attempt_number in range(1, max_rate_limit_retries + 2):
                if pacer:
                    waited = pacer.wait_for_capacity()
                    if waited:
                        log(f"  paced: waited {waited:.0f}s for token budget")
                recorder = UsageRecorder()
                record = {
                    "case_id": case.id,
                    "repetition": repetition,
                    "attempt": attempt_number,
                    "started_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                }
                start = time.monotonic()
                try:
                    output = analyze(case, recorder)
                    record.update(status="ok", output=output, checks=evaluate_output(case, output))
                except litellm.RateLimitError as exc:
                    info = classify_rate_limit(exc)
                    record.update(
                        status="rate_limited",
                        error_type=_error_type(exc),
                        error=_safe_error(exc),
                        rate_limit={"kind": info.kind.value, "retry_after": info.retry_after_seconds},
                    )
                except Exception as exc:  # noqa: BLE001 - every failure is recorded
                    record.update(status="failed", error_type=_error_type(exc), error=_safe_error(exc))
                    record["config_error"] = is_provider_config_error(exc)

                record["latency_seconds"] = round(time.monotonic() - start, 2)
                record["usage"] = recorder.as_dict()
                record["grounding_reasons"] = recorder.grounding_reasons
                attempts.append(record)
                if pacer:
                    pacer.record(recorder.as_dict()["total_tokens"])
                log(
                    f"[rep {repetition}] {case.id}: {record['status']}"
                    + (f" score={record['checks']['score']}" if record["status"] == "ok" else "")
                    + f" ({record['latency_seconds']}s, {record['usage']['total_tokens']} tokens)"
                )

                if record["status"] == "rate_limited":
                    if record["rate_limit"]["kind"] == RateLimitKind.DAILY.value:
                        return attempts, "daily quota exhausted"
                    if attempt_number <= max_rate_limit_retries:
                        wait = (record["rate_limit"]["retry_after"] or 60) + 2
                        log(f"  rate limited; retrying in {wait:.0f}s")
                        sleep(wait)
                        continue
                if record["status"] == "failed" and record.get("config_error"):
                    return attempts, "provider configuration error"
                break
    return attempts, None


def _git(*args: str) -> str | None:
    try:
        return subprocess.run(
            ["git", *args], cwd=REPO_ROOT, capture_output=True, text=True, check=True
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def app_code_sha256() -> str:
    """Fingerprint of the evaluated application code (app/, excluding caches),
    so a run identifies the exact code even when the working tree is dirty.
    Platform-independent: paths use "/" and line endings are normalized to
    LF, so the same commit fingerprints identically on Windows and macOS."""
    import hashlib

    digest = hashlib.sha256()
    for path in sorted((REPO_ROOT / "app").rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts:
            digest.update(path.relative_to(REPO_ROOT).as_posix().encode())
            digest.update(path.read_bytes().replace(b"\r\n", b"\n"))
    return digest.hexdigest()


def build_meta(dataset, cases: list[Case], repetitions: int, settings: dict, label: str | None) -> dict:
    from app import config
    from app.services import ai_service, scoring

    status = _git("status", "--porcelain")
    return {
        "format_version": EVAL_FORMAT_VERSION,
        "label": label,
        "timestamp": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "git_commit": _git("rev-parse", "HEAD"),
        "git_dirty": bool(status) if status is not None else None,
        "app_code_sha256": app_code_sha256(),
        "model": config.MODEL_NAME,
        "embedding_model": config.EMBEDDING_MODEL,
        "app_config": {
            "temperature": config.LLM_TEMPERATURE,
            "max_output_tokens": config.LLM_MAX_OUTPUT_TOKENS,
            "timeout_seconds": config.LLM_TIMEOUT_SECONDS,
            "transient_retries": config.LLM_TRANSIENT_RETRIES,
            "max_agent_iterations": ai_service.MAX_AGENT_ITERATIONS,
            "max_tool_calls": ai_service.MAX_TOOL_CALLS_PER_REQUEST,
            "scoring_version": scoring.SCORING_VERSION,
        },
        "eval_settings": {"repetitions": repetitions, **settings},
        "dataset_version": dataset.version,
        "dataset_sha256": dataset.sha256,
        "case_ids": [c.id for c in cases],
        "python": platform.python_version(),
    }
