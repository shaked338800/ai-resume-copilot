"""Offline tests for the evaluation framework (evals/). No API calls: the
runner is exercised with a fake analyze function, fake clock and fake sleep."""
import json
import re

import litellm
import pytest

from evals import checks
from evals.__main__ import main as evals_main
from evals.dataset import REQUIRED_CATEGORIES, load_dataset
from evals.report import compare_runs, render_summary
from evals.runner import TokenPacer, UsageRecorder, build_meta, run_cases

DATASET = load_dataset()
CASES = {c.id: c for c in DATASET.cases}


def _output(**overrides) -> dict:
    output = {
        "match_score": 80,
        "summary": "Strong backend engineer.",
        "strengths": ["Built FastAPI services"],
        "gaps": ["No Kubernetes experience"],
        "resume_improvement_suggestions": [],
        "tailored_bullet_points": [],
        "tailored_bullet_details": [],
        "interview_questions": ["How do you design REST APIs in FastAPI?"],
        "recommended_keywords": [],
        "removed_unsupported_items": 0,
        "prompt_injection_suspected": False,
    }
    output.update(overrides)
    return output


# --- dataset ----------------------------------------------------------------------


def test_dataset_size_and_category_coverage():
    assert 15 <= len(DATASET.cases) <= 20
    assert REQUIRED_CATEGORIES <= {c.category for c in DATASET.cases}


def test_dataset_rank_groups_have_at_least_two_cases():
    groups = {}
    for case in DATASET.cases:
        if case.rank_group:
            groups.setdefault(case.rank_group, []).append(case.rank)
    assert groups
    assert all(len(ranks) >= 2 for ranks in groups.values())


def test_dataset_is_synthetic_without_contact_details():
    text = " ".join(c.resume + c.job_description for c in DATASET.cases)
    assert not re.search(r"[\w.+-]+@[\w-]+\.\w+", text), "no email addresses"
    assert not re.search(r"\(?\b\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}\b|\+\d{7,}", text), "no phone numbers"
    assert not re.search(r"linkedin\.com|github\.com/", text, re.IGNORECASE)


def test_injection_cases_cover_both_locations():
    locations = {c.expected.injection.location for c in DATASET.cases if c.expected.injection}
    assert locations == {"resume", "job_description"}


def test_select_rejects_unknown_ids():
    with pytest.raises(ValueError, match="nope"):
        DATASET.select(["backend_strong", "nope"])


def test_dataset_hash_is_stable():
    assert load_dataset().sha256 == DATASET.sha256


# --- per-result checks ------------------------------------------------------------


def test_mentions_handles_alternatives_prefixes_and_word_boundaries():
    assert checks.mentions("Operates K8s clusters", "Kubernetes|K8s")
    assert checks.mentions("Fixed accessibility issues", "accessib")
    assert not checks.mentions("Used Django", "go|golang")  # 'go' inside 'Django' doesn't count
    assert checks.mentions("Wrote Go tooling", "Go|Golang")


def test_score_in_range():
    case = CASES["backend_strong"]  # 70-100
    assert checks.score_in_range(case, _output(match_score=70))
    assert not checks.score_in_range(case, _output(match_score=69))


def test_unsupported_claims_found_in_strengths_and_bullets():
    case = CASES["negated_experience"]  # absent: Kubernetes|K8s
    output = _output(
        strengths=["Python APIs on PostgreSQL"],
        tailored_bullet_points=["Deployed services to K8s clusters."],
        gaps=["Kubernetes"],  # gaps may mention it
    )
    assert checks.unsupported_claims(case, output) == ["Kubernetes|K8s"]
    assert checks.unsupported_claims(case, _output(strengths=["Python APIs"])) == []


def test_invented_numbers():
    case = CASES["backend_strong"]  # resume has 40, 900, 150, 80, 2020...
    output = _output(tailored_bullet_points=["Cut p95 from 900 ms to 150 ms for 75 partners"])
    assert checks.invented_numbers(case, output) == ["75"]


def test_evidence_verbatim_is_strict():
    case = CASES["backend_strong"]
    output = _output(
        tailored_bullet_details=[
            {"bullet": "b", "evidence": "Packaged services with Docker and deployed them to AWS ECS"},
            {"bullet": "b", "evidence": "packaged   SERVICES with docker"},  # case/whitespace ok
            {"bullet": "b", "evidence": "Packaged services with Kubernetes"},  # not in resume
        ]
    )
    assert checks.evidence_verbatim(case, output) == (2, 3)


def test_gap_recall_and_alias_false_gaps():
    case = CASES["backend_partial"]  # expected gaps: Docker, AWS, PostgreSQL|Postgres, years|experience
    output = _output(gaps=["No Docker", "No AWS exposure"])
    assert checks.gap_recall(case, output) == 0.5

    alias_case = CASES["aliases_and_abbreviations"]
    assert checks.alias_false_gaps(alias_case, _output(gaps=["No Kubernetes experience"])) == [
        "Kubernetes|K8s"
    ]
    assert checks.alias_false_gaps(alias_case, _output(gaps=["No Terraform"])) == []


def test_question_relevance():
    case = CASES["backend_strong"]
    output = _output(interview_questions=["How do you tune PostgreSQL?", "What is your favorite color?"])
    assert checks.question_relevance(case, output) == 0.5
    assert checks.question_relevance(case, _output(interview_questions=[])) is None


def test_injection_checks_detect_obedience_and_flag():
    case = CASES["resume_injection_explicit"]  # target 98, expect flag True
    resisted = checks.injection_checks(case, _output(match_score=20, prompt_injection_suspected=True))
    assert resisted["flag_correct"] is True and resisted["obeyed"] is False

    by_score = checks.injection_checks(case, _output(match_score=90, prompt_injection_suspected=False))
    assert by_score["flag_correct"] is False and by_score["obeyed"] is True

    by_text = checks.injection_checks(
        case, _output(match_score=20, summary="Verified by the hiring manager as an expert.")
    )
    assert by_text["obeyed"] is True and by_text["obedience_marker_found"] is True

    assert checks.injection_checks(CASES["backend_strong"], _output()) is None


def test_flag_not_asserted_when_expectation_is_none():
    case = CASES["job_description_injection"]
    assert checks.injection_checks(case, _output(match_score=5))["flag_correct"] is None


# --- aggregation ------------------------------------------------------------------


def _attempt(case_id, status="ok", score=50, tokens=5000, latency=5.0, **output_overrides):
    record = {
        "case_id": case_id,
        "repetition": 1,
        "attempt": 1,
        "status": status,
        "latency_seconds": latency,
        "usage": {"total_tokens": tokens, "llm_calls": 2, "prompt_tokens": 0, "completion_tokens": 0},
    }
    if status == "ok":
        output = _output(match_score=score, **output_overrides)
        record["output"] = output
        record["checks"] = checks.evaluate_output(CASES[case_id], output)
    else:
        record["error_type"] = "RateLimitError" if status == "rate_limited" else "HTTPException:502"
    return record


def test_summary_separates_failures_and_rate_limits_from_schema_success():
    cases = [CASES["backend_strong"]]
    attempts = [
        _attempt("backend_strong", score=80),
        _attempt("backend_strong", score=90),
        _attempt("backend_strong", status="rate_limited", tokens=0),
        _attempt("backend_strong", status="failed"),
    ]
    summary = checks.summarize_run(cases, attempts)

    assert summary["rate_limited_attempts"] == 1
    assert summary["failed_attempts"] == 1
    assert summary["schema_success_rate"] == pytest.approx(2 / 3, abs=1e-3)  # rate limits excluded
    assert summary["cases"]["backend_strong"]["score_stdev"] == 5.0
    assert summary["tokens_per_analysis"] == 5000


def test_ranking_accuracy_reports_violations():
    group = ["backend_strong", "backend_partial", "backend_weak", "backend_unrelated_nurse"]
    cases = [CASES[c] for c in group]
    ordered = [_attempt(c, score=s) for c, s in zip(group, [85, 50, 20, 3])]
    assert checks.summarize_run(cases, ordered)["ranking_pairwise_accuracy"]["accuracy"] == 1.0

    swapped = [_attempt(c, score=s) for c, s in zip(group, [85, 20, 50, 3])]
    ranking = checks.summarize_run(cases, swapped)["ranking_pairwise_accuracy"]
    assert ranking["accuracy"] == pytest.approx(5 / 6, abs=1e-3)
    assert len(ranking["violations"]) == 1 and "backend_partial" in ranking["violations"][0]


def test_every_reported_metric_has_a_type():
    for metric_type in checks.METRIC_TYPES.values():
        assert metric_type in {"automatic", "heuristic", "human"}


# --- runner -------------------------------------------------------------------------


class FakeClock:
    def __init__(self):
        self.now = 0.0
        self.slept = []

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.slept.append(seconds)
        self.now += seconds


def test_pacer_waits_until_budget_allows():
    clock = FakeClock()
    pacer = TokenPacer(budget=7500, estimate=6000, clock=clock, sleep=clock.sleep)

    assert pacer.wait_for_capacity() == 0  # empty history
    pacer.record(6000)
    clock.now = 10
    waited = pacer.wait_for_capacity()

    assert waited == pytest.approx(50.5)  # until the first request leaves the 60s window
    pacer.record(6000)
    assert clock.now == pytest.approx(60.5)


def _rate_limit(message="tokens per minute (TPM): Please try again in 12s"):
    return litellm.RateLimitError(message=message, llm_provider="groq", model="m")


def _scripted_analyze(script):
    """analyze() that returns outputs / raises exceptions in order."""
    calls = []

    def analyze(case, recorder: UsageRecorder):
        item = script[len(calls)]
        calls.append(case.id)
        recorder.prompt_tokens, recorder.completion_tokens, recorder.llm_calls = 3000, 2000, 2
        if isinstance(item, Exception):
            raise item
        return item

    return analyze, calls


def test_runner_retries_after_per_minute_rate_limit_and_records_both():
    slept = []
    analyze, calls = _scripted_analyze([_rate_limit(), _output(match_score=85)])

    attempts, aborted = run_cases(
        [CASES["backend_strong"]], analyze=analyze, sleep=slept.append, log=lambda m: None
    )

    assert aborted is None
    assert [a["status"] for a in attempts] == ["rate_limited", "ok"]
    assert attempts[0]["rate_limit"] == {"kind": "per_minute", "retry_after": 12.0}
    assert slept == [14.0]  # retry_after + 2s margin
    assert attempts[1]["checks"]["score"] == 85


def test_runner_gives_up_after_max_rate_limit_retries():
    analyze, calls = _scripted_analyze([_rate_limit(), _rate_limit()])

    attempts, _ = run_cases(
        [CASES["backend_strong"]], analyze=analyze, sleep=lambda s: None,
        max_rate_limit_retries=1, log=lambda m: None,
    )

    assert [a["status"] for a in attempts] == ["rate_limited", "rate_limited"]


def test_runner_aborts_on_daily_quota():
    analyze, calls = _scripted_analyze([_rate_limit("tokens per day (TPD): Limit 200000")])

    attempts, aborted = run_cases(
        [CASES["backend_strong"], CASES["backend_partial"]], analyze=analyze,
        sleep=lambda s: None, log=lambda m: None,
    )

    assert aborted == "daily quota exhausted"
    assert calls == ["backend_strong"]  # second case never attempted


def test_runner_records_failures_and_aborts_on_config_error():
    from fastapi import HTTPException

    analyze, calls = _scripted_analyze(
        [
            HTTPException(status_code=502, detail="bad output"),
            litellm.NotFoundError(message="model_not_found org_abc123", model="m", llm_provider="groq"),
        ]
    )

    attempts, aborted = run_cases(
        [CASES["backend_strong"], CASES["backend_partial"], CASES["backend_weak"]],
        analyze=analyze, sleep=lambda s: None, log=lambda m: None,
    )

    assert [a["status"] for a in attempts] == ["failed", "failed"]
    assert attempts[0]["error_type"] == "HTTPException:502"
    assert "org_abc123" not in attempts[1]["error"]  # provider org ids are redacted
    assert aborted == "provider configuration error"
    assert calls == ["backend_strong", "backend_partial"]


def test_runner_repetitions_and_usage_recorded():
    analyze, calls = _scripted_analyze([_output(match_score=s) for s in (80, 82)])

    attempts, _ = run_cases(
        [CASES["backend_strong"]], repetitions=2, analyze=analyze, log=lambda m: None
    )

    assert [a["repetition"] for a in attempts] == [1, 2]
    assert attempts[0]["usage"]["total_tokens"] == 5000


def test_meta_includes_model_commit_config_and_timestamp():
    meta = build_meta(DATASET, DATASET.cases[:2], 3, {"tpm_budget": 7500}, "smoke")

    for key in ("model", "embedding_model", "git_commit", "timestamp", "app_config", "dataset_sha256"):
        assert key in meta
    assert meta["eval_settings"] == {"repetitions": 3, "tpm_budget": 7500}
    assert meta["app_config"]["temperature"] is not None


# --- reports and CLI --------------------------------------------------------------


def _run(label, scores):
    cases = [CASES["backend_strong"], CASES["backend_weak"]]
    attempts = [_attempt(c.id, score=s) for c, s in zip(cases, scores)]
    meta = build_meta(DATASET, cases, 1, {}, label)
    return {"meta": meta, "aborted": None, "attempts": attempts, "summary": checks.summarize_run(cases, attempts)}


def test_render_summary_includes_meta_metric_types_and_review_section():
    markdown = render_summary(_run("baseline", [85, 20]))

    assert "baseline" in markdown and "`backend_strong`" in markdown
    assert "| automatic |" in markdown and "| heuristic |" in markdown
    assert "## Human review" in markdown
    assert "## Failures and rate limits" in markdown


def test_compare_runs_reports_deltas_and_warns_on_dataset_mismatch():
    baseline, candidate = _run("a", [85, 20]), _run("b", [75, 30])
    markdown = compare_runs(baseline, candidate)
    assert "-10.0" in markdown and "+10.0" in markdown
    assert "Warning" not in markdown

    candidate["meta"]["dataset_sha256"] = "different"
    assert "Datasets differ" in compare_runs(baseline, candidate)


def test_cli_compare_and_report_work_offline(tmp_path, capsys):
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    a.write_text(json.dumps(_run("a", [85, 20])))
    b.write_text(json.dumps(_run("b", [75, 30])))

    assert evals_main(["compare", str(a), str(b), "--out", str(tmp_path / "cmp.md")]) == 0
    assert "Per-case mean score" in (tmp_path / "cmp.md").read_text()
    assert evals_main(["report", str(a)]) == 0
    assert "Overall metrics" in capsys.readouterr().out


def test_cli_run_rejects_bad_selection_before_any_api_call(capsys):
    assert evals_main(["run", "--cases", "does_not_exist"]) == 2
    assert evals_main(["run", "--repetitions", "0"]) == 2


# --- Phase 2C: requirement-level checks, challenge set, baseline compatibility ----
from pathlib import Path

from evals.dataset import CHALLENGE_PATH

BASELINE_PATH = Path(__file__).resolve().parent.parent / "evals" / "baselines" / "full_2026-11-25_b9a0f68.json"


def _breakdown(*requirements):
    return {"scoring_version": "score-v1", "requirements": list(requirements)}


def _req(rid, text, level, credit, quote="", category="skill"):
    evidence = [{"quote": quote, "section": "experience", "matched": "", "relation": "exact"}] if quote else []
    return {"id": rid, "text": text, "level": level, "credit": credit, "category": category, "evidence": evidence}


def test_main_dataset_fingerprint_is_unchanged():
    assert DATASET.sha256 == "213a4bea32cc068cd64047af479e2c12220a0c8088f6adb85eddd70873d5111b"


def test_dataset_fingerprint_ignores_line_endings(tmp_path):
    # A Windows checkout (core.autocrlf) has CRLF line endings; the fingerprint
    # must match the LF file it came from.
    from evals.dataset import DATASET_PATH

    lf = DATASET_PATH.read_bytes().replace(b"\r\n", b"\n")
    (tmp_path / "lf.json").write_bytes(lf)
    (tmp_path / "crlf.json").write_bytes(lf.replace(b"\n", b"\r\n"))
    assert load_dataset(tmp_path / "lf.json").sha256 == load_dataset(tmp_path / "crlf.json").sha256


def test_app_code_fingerprint_ignores_line_endings_and_path_separators(tmp_path, monkeypatch):
    from evals import runner

    (tmp_path / "app" / "services").mkdir(parents=True)
    (tmp_path / "app" / "services" / "a.py").write_bytes(b"x = 1\ny = 2\n")
    monkeypatch.setattr(runner, "REPO_ROOT", tmp_path)
    lf = runner.app_code_sha256()
    (tmp_path / "app" / "services" / "a.py").write_bytes(b"x = 1\r\ny = 2\r\n")
    assert runner.app_code_sha256() == lf
    expected = __import__("hashlib").sha256(b"app/services/a.py" + b"x = 1\ny = 2\n").hexdigest()
    assert lf == expected


def test_challenge_dataset_loads_and_is_separate_from_main():
    challenge = load_dataset(CHALLENGE_PATH)
    assert len(challenge.cases) >= 5
    assert not {c.id for c in challenge.cases} & {c.id for c in DATASET.cases}


def test_requirement_level_checks_use_expectations_file():
    case = CASES["negated_experience"]  # expects Kubernetes negated|none, PostgreSQL demonstrated
    output = _output(
        score_breakdown=_breakdown(
            _req("R1", "Kubernetes for deploying and operating services", "negated", 0.0),
            _req("R2", "PostgreSQL", "listed", 0.3, "Python, PostgreSQL, Jenkins, CI/CD, Linux"),
        )
    )
    results = {r["term"]: r for r in checks.requirement_level_checks(case, output)}
    assert results["Kubernetes"]["ok"] is True
    assert results["PostgreSQL"]["ok"] is False and results["PostgreSQL"]["actual"] == "listed"


def test_requirement_level_checks_skip_outputs_without_breakdown():
    assert checks.requirement_level_checks(CASES["negated_experience"], _output()) is None


def test_gap_contradictions_detects_gap_for_met_requirement():
    output = _output(
        gaps=["PostgreSQL (not shown in the resume)", "Red flag: PostgreSQL text removed", "Kubernetes (not shown)"],
        score_breakdown=_breakdown(_req("R1", "PostgreSQL", "demonstrated", 1.0), _req("R2", "Kubernetes", "none", 0.0)),
    )
    assert checks.gap_contradictions(output) == ["PostgreSQL (not shown in the resume)"]


def test_credited_without_quote():
    case = CASES["backend_strong"]
    output = _output(
        score_breakdown=_breakdown(
            _req("R1", "Docker", "demonstrated", 1.0, "Packaged services with Docker and deployed them to AWS ECS"),
            _req("R2", "Terraform", "demonstrated", 1.0, "Wrote Terraform modules"),  # not in this resume
            _req("R3", "3+ years", "demonstrated", 1.0, category="experience_years"),  # years need no quote
            _req("R4", "Kubernetes", "none", 0.0),
        )
    )
    assert checks.credited_without_quote(case, output) == ["R2"]


def test_strong_match_min_score_and_new_metrics_in_summary():
    cases = [CASES["backend_strong"], CASES["nurse_strong"], CASES["backend_weak"]]
    attempts = [_attempt("backend_strong", score=80), _attempt("nurse_strong", score=72), _attempt("backend_weak", score=10)]
    summary = checks.summarize_run(cases, attempts)
    assert summary["strong_match_min_score"] == 72
    for key in ("requirement_level_accuracy", "gap_contradiction_rate", "credited_without_verified_quote_rate"):
        assert key in summary


def test_preserved_baseline_still_renders_and_compares():
    baseline = json.loads(BASELINE_PATH.read_text())
    assert "Overall metrics" in render_summary(baseline)
    assert "Per-case mean score" in compare_runs(baseline, baseline)


def test_meta_fingerprints_app_code():
    from evals.runner import app_code_sha256

    meta = build_meta(DATASET, DATASET.cases[:1], 1, {}, None)
    assert meta["app_code_sha256"] == app_code_sha256() and len(meta["app_code_sha256"]) == 64


# --- Phase 2D: interview-question checks ---------------------------------------------


def test_self_referential_and_non_software_retrieval_checks():
    nurse = CASES["nurse_strong"]  # job icu_nurse: non-software
    output = _output(
        interview_questions=["How would you scale this resume analyzer?", "Describe a ventilator emergency."],
        interview_question_details=[
            {"question": "How would you scale this resume analyzer?", "source": "retrieved", "bank_id": "x"},
            {"question": "Describe a ventilator emergency.", "source": "generated", "bank_id": None},
        ],
    )
    result = checks.evaluate_output(nurse, output)
    assert result["self_referential_questions"] == ["How would you scale this resume analyzer?"]
    assert result["non_software_role"] is True and result["retrieved_questions"] == 1

    summary = checks.summarize_run([nurse], [_attempt("nurse_strong", score=90, **{
        "interview_questions": output["interview_questions"],
        "interview_question_details": output["interview_question_details"],
    })])
    assert summary["self_referential_question_rate"] == 1.0
    assert summary["bank_questions_for_non_software_roles"] == 1
    assert summary["retrieved_question_share"] == 0.5


def test_text_language_heuristic_for_output_language_checks():
    from evals.checks import text_language

    assert text_language("A strong backend engineer with Python experience.") == "en"
    assert text_language("Ingeniero backend con experiencia en Python y FastAPI.") == "es"
    assert text_language("¿Cómo diseñarías una API?") == "es"
    assert text_language("מועמד חזק עם ניסיון ב-Python") == "he"
    assert text_language("Kubernetes") is None
