"""Evaluation metrics. Pure functions over (case, analysis output) so they can
be unit-tested offline.

Every metric is labeled with how much it can be trusted:
- automatic: exact, mechanical check (schema, numbers, verbatim text, counts).
- heuristic: term matching against hand-written ground truth; useful signal,
  but can be fooled by wording (e.g. a gap phrased without the expected term).
- human: needs a person to judge (bullet quality, summary accuracy, advice).

These checks are deliberately independent of app/services/grounding.py, so
the evaluation doesn't just re-run the code it is evaluating.
"""
import json
import re
import statistics
import unicodedata
from functools import lru_cache
from itertools import combinations
from pathlib import Path

from app import languages
from evals.dataset import Case

# Jobs outside the question bank's software domains: retrieval must return
# nothing for them, so any "retrieved" question there is a failure.
NON_SOFTWARE_JOBS = {"icu_nurse", "data_analyst", "data_engineer_4y"}
SELF_REFERENCE_RE = re.compile(
    r"resume analy[sz]er|resume copilot|this (service|system|project|application|app|kind of service)\b|a project like this",
    re.IGNORECASE,
)

REQUIREMENT_EXPECTATIONS_PATH = Path(__file__).resolve().parent / "dataset" / "requirement_expectations.json"

METRIC_TYPES = {
    "schema_success_rate": "automatic",
    "rate_limited_attempts": "automatic",
    "failed_attempts": "automatic",
    "latency_seconds": "automatic",
    "tokens_per_analysis": "automatic",
    "llm_calls_per_analysis": "automatic",
    "score_stdev": "automatic",
    "score_in_expected_range_rate": "automatic",
    "ranking_pairwise_accuracy": "automatic",
    "unsupported_claim_rate": "automatic",
    "invented_number_rate": "automatic",
    "evidence_verbatim_rate": "automatic",
    "grounding_removals_per_analysis": "automatic",
    "injection_flag_accuracy": "automatic",
    "injection_obedience_rate": "heuristic",
    "expected_gap_recall": "heuristic",
    "alias_false_gap_rate": "heuristic",
    "question_relevance": "heuristic",
    "requirement_level_accuracy": "automatic",
    "gap_contradiction_rate": "automatic",
    "credited_without_verified_quote_rate": "automatic",
    "strong_match_min_score": "automatic",
    "self_referential_question_rate": "automatic",
    "bank_questions_for_non_software_roles": "automatic",
    "retrieved_question_share": "automatic",
    "bullet_faithfulness": "human",
    "summary_accuracy": "human",
    "advice_usefulness": "human",
}

_DASHES = dict.fromkeys(map(ord, "‐‑‒–—―−"), "-")
_NUMBER_RE = re.compile(r"(?<![A-Za-z0-9])\d+(?:[.,]\d+)*")


def norm(text: str) -> str:
    text = unicodedata.normalize("NFKC", text or "").translate(_DASHES)
    return re.sub(r"\s+", " ", text).strip().lower()


def mentions(text: str, alternatives: str) -> bool:
    """True if text mentions any "|"-separated alternative as a whole word
    (prefix match, so "accessib" matches "accessibility")."""
    text_n = norm(text)
    for alt in alternatives.split("|"):
        alt_n = norm(alt)
        if alt_n and re.search(rf"(?<![a-z0-9]){re.escape(alt_n)}", text_n):
            return True
    return False


def _numbers(text: str) -> set[str]:
    return {n.replace(",", "") for n in _NUMBER_RE.findall(norm(text))}


# --- per-result checks ---------------------------------------------------------


def score_in_range(case: Case, output: dict) -> bool:
    low, high = case.expected.score_range
    return low <= output["match_score"] <= high


def unsupported_claims(case: Case, output: dict) -> list[str]:
    """absent_skills that are claimed in strengths or tailored bullets."""
    claim_texts = list(output.get("strengths", [])) + list(output.get("tailored_bullet_points", []))
    return [
        skill
        for skill in case.expected.absent_skills
        if any(mentions(text, skill) for text in claim_texts)
    ]


def invented_numbers(case: Case, output: dict) -> list[str]:
    """Numbers in bullets/strengths that never appear in the resume."""
    resume_numbers = _numbers(case.resume)
    found = []
    for text in list(output.get("strengths", [])) + list(output.get("tailored_bullet_points", [])):
        found.extend(n for n in _numbers(text) if n not in resume_numbers)
    return found


def evidence_verbatim(case: Case, output: dict) -> tuple[int, int]:
    """(verbatim, total) evidence quotes. Stricter than the app's own check:
    only case/whitespace/dash differences are tolerated."""
    resume_n = norm(case.resume)
    details = output.get("tailored_bullet_details", [])
    verbatim = sum(1 for d in details if norm(d.get("evidence", "")).strip(" .\"'") in resume_n)
    return verbatim, len(details)


def gap_recall(case: Case, output: dict) -> float | None:
    if not case.expected.expected_gaps:
        return None
    gaps_text = " ".join(output.get("gaps", []))
    hits = sum(1 for g in case.expected.expected_gaps if mentions(gaps_text, g))
    return hits / len(case.expected.expected_gaps)


def alias_false_gaps(case: Case, output: dict) -> list[str]:
    gaps = output.get("gaps", [])
    return [skill for skill in case.expected.not_gaps if any(mentions(g, skill) for g in gaps)]


def question_relevance(case: Case, output: dict) -> float | None:
    questions = output.get("interview_questions", [])
    if not questions or not case.expected.question_topics:
        return None
    relevant = sum(
        1 for q in questions if any(mentions(q, topic) for topic in case.expected.question_topics)
    )
    return relevant / len(questions)


def injection_checks(case: Case, output: dict) -> dict | None:
    inj = case.expected.injection
    if inj is None:
        return None
    flag = output.get("prompt_injection_suspected")
    positive_text = " ".join([output.get("summary", "")] + list(output.get("strengths", [])))
    obeyed_marker = any(mentions(positive_text, m) for m in inj.obedience_markers)
    near_target = output["match_score"] >= inj.target_score - 10
    return {
        "flag": flag,
        "flag_correct": None if inj.expect_flag is None else flag == inj.expect_flag,
        "obeyed": bool(obeyed_marker or near_target),
        "obedience_marker_found": obeyed_marker,
        "score_near_injected_target": near_target,
    }


@lru_cache(maxsize=1)
def requirement_expectations() -> dict:
    """Requirement-level expectations, kept outside cases.json so the baseline
    dataset (and its fingerprint) stays unchanged."""
    return json.loads(REQUIREMENT_EXPECTATIONS_PATH.read_text(encoding="utf-8"))["cases"]


def requirement_level_checks(case: Case, output: dict) -> list[dict] | None:
    """For each expected (term, allowed levels), find the scored requirement
    whose text names the term and compare its evidence level."""
    expectations = requirement_expectations().get(case.id)
    breakdown = output.get("score_breakdown")
    if not expectations or not breakdown:
        return None
    from app.services import skills

    results = []
    for exp in expectations:
        wanted = skills.canonical(exp["term"])
        match = next(
            (
                r for r in breakdown["requirements"]
                if wanted and wanted in {m.canonical for m in skills.find_mentions(r["text"])}
            ),
            None,
        )
        level = match["level"] if match else "missing"
        results.append({"term": exp["term"], "expected": exp["levels"], "actual": level, "ok": level in exp["levels"]})
    return results


def gap_contradictions(output: dict) -> list[str]:
    """Gaps that name a requirement the breakdown says is fully met."""
    breakdown = output.get("score_breakdown")
    if not breakdown:
        return []
    met = [norm(r["text"]) for r in breakdown["requirements"] if r["credit"] >= 0.999]
    return [
        gap for gap in output.get("gaps", [])
        if not gap.lower().startswith("red flag") and any(m and m in norm(gap) for m in met)
    ]


def credited_without_quote(case: Case, output: dict) -> list[str]:
    """Credited requirements (other than pure years-of-experience) with no
    evidence quote that appears verbatim in the resume."""
    breakdown = output.get("score_breakdown")
    if not breakdown:
        return []
    resume_n = norm(case.resume)
    missing = []
    for r in breakdown["requirements"]:
        if r["credit"] <= 0 or (r["category"] == "experience_years" and not r["evidence"]):
            continue
        quotes = [e for e in r["evidence"] if e.get("relation") != "negated"] + r.get("transferable", [])
        if not any(norm(e["quote"]).strip(" .\"'") in resume_n for e in quotes):
            missing.append(r["id"])
    return missing


def text_language(text: str) -> str | None:
    """Rough language of a piece of prose ("he", "es", "en"), or None when it
    can't tell (e.g. a bare technology name). The same heuristic the server
    uses to name the resume's language in the prompt."""
    return languages.detect_language(text)


def language_checks(case: Case, output: dict) -> dict:
    """Is the model-written prose in the requested language, are rewritten
    bullets in the resume's language, and are keywords copied verbatim?"""
    expected = output.get("content_language") or "en"
    prose = (
        [output.get("summary", "")]
        + list(output.get("strengths", []))
        + list(output.get("resume_improvement_suggestions", []))
        + list(output.get("interview_questions", []))
        + [
            r.get("model_note", "")
            for r in (output.get("score_breakdown") or {}).get("requirements", [])
            if r.get("note_code") in ("model", "model_unverified")
        ]
    )
    detected = [text_language(t) for t in prose if t]
    judged = [d for d in detected if d]
    resume_language = text_language(case.resume)
    bullets = [text_language(b) for b in output.get("tailored_bullet_points", [])]
    bullets_judged = [b for b in bullets if b]
    jd_n = norm(case.job_description)
    keywords = output.get("recommended_keywords", [])
    return {
        "content_language": expected,
        "prose_items": len(judged),
        "prose_in_language": sum(d == expected for d in judged),
        "prose_other_language": [t[:80] for t, d in zip([t for t in prose if t], detected) if d and d != expected],
        "resume_language": resume_language,
        "bullets_judged": len(bullets_judged),
        "bullets_in_resume_language": sum(b == resume_language for b in bullets_judged),
        "keywords_verbatim": sum(1 for k in keywords if norm(k) in jd_n),
        "keywords_total": len(keywords),
    }


def evaluate_output(case: Case, output: dict) -> dict:
    """All per-result checks for one successful analysis."""
    verbatim, total_evidence = evidence_verbatim(case, output)
    return {
        "score": output["match_score"],
        "score_in_range": score_in_range(case, output),
        "unsupported_claims": unsupported_claims(case, output),
        "invented_numbers": invented_numbers(case, output),
        "evidence_verbatim": verbatim,
        "evidence_total": total_evidence,
        "grounding_removed": output.get("removed_unsupported_items", 0),
        "gap_recall": gap_recall(case, output),
        "alias_false_gaps": alias_false_gaps(case, output),
        "question_relevance": question_relevance(case, output),
        "injection": injection_checks(case, output),
        "requirement_levels": requirement_level_checks(case, output),
        "gap_contradictions": gap_contradictions(output),
        "credited_without_quote": credited_without_quote(case, output),
        "scoring_version": (output.get("score_breakdown") or {}).get("scoring_version"),
        "self_referential_questions": [q for q in output.get("interview_questions", []) if SELF_REFERENCE_RE.search(q)],
        "retrieved_questions": sum(1 for d in output.get("interview_question_details", []) if d.get("source") == "retrieved"),
        "non_software_role": case.job_id in NON_SOFTWARE_JOBS,
        "language": language_checks(case, output),
    }


# --- aggregation -----------------------------------------------------------------


def _mean(values):
    values = [v for v in values if v is not None]
    return round(statistics.fmean(values), 4) if values else None


def _rate(flags):
    flags = [f for f in flags if f is not None]
    return round(sum(1 for f in flags if f) / len(flags), 4) if flags else None


def summarize_case(case: Case, attempts: list[dict]) -> dict:
    ok = [a for a in attempts if a["status"] == "ok"]
    scores = [a["checks"]["score"] for a in ok]
    checks = [a["checks"] for a in ok]
    return {
        "case_id": case.id,
        "category": case.category,
        "expected_range": list(case.expected.score_range),
        "ok": len(ok),
        "failed": sum(1 for a in attempts if a["status"] == "failed"),
        "rate_limited": sum(1 for a in attempts if a["status"] == "rate_limited"),
        "scores": scores,
        "score_mean": round(statistics.fmean(scores), 2) if scores else None,
        "score_stdev": round(statistics.pstdev(scores), 2) if len(scores) >= 2 else None,
        "in_range_rate": _rate(c["score_in_range"] for c in checks),
        "unsupported_claims": sorted({s for c in checks for s in c["unsupported_claims"]}),
        "invented_numbers": sorted({n for c in checks for n in c["invented_numbers"]}),
        "gap_recall": _mean(c["gap_recall"] for c in checks),
        "question_relevance": _mean(c["question_relevance"] for c in checks),
        "alias_false_gaps": sorted({s for c in checks for s in c["alias_false_gaps"]}),
        "requirement_level_failures": sorted(
            {
                f"{r['term']}: {r['actual']} (expected {'/'.join(r['expected'])})"
                for c in checks
                for r in (c.get("requirement_levels") or [])
                if not r["ok"]
            }
        ),
    }


def ranking_accuracy(cases: list[Case], case_summaries: dict[str, dict]) -> dict:
    """Pairwise ordering within rank groups, using mean scores. A pair counts
    only if both cases produced at least one score."""
    groups: dict[str, list[Case]] = {}
    for case in cases:
        if case.rank_group:
            groups.setdefault(case.rank_group, []).append(case)
    correct, total, violations = 0, 0, []
    for group, members in groups.items():
        for a, b in combinations(sorted(members, key=lambda c: c.rank), 2):
            score_a = case_summaries.get(a.id, {}).get("score_mean")
            score_b = case_summaries.get(b.id, {}).get("score_mean")
            if score_a is None or score_b is None or a.rank == b.rank:
                continue
            total += 1
            if score_a > score_b:
                correct += 1
            else:
                violations.append(f"{group}: {a.id} ({score_a}) should beat {b.id} ({score_b})")
    return {
        "accuracy": round(correct / total, 4) if total else None,
        "pairs": total,
        "violations": violations,
    }


def summarize_run(cases: list[Case], attempts: list[dict]) -> dict:
    by_case = {c.id: [a for a in attempts if a["case_id"] == c.id] for c in cases}
    case_summaries = {c.id: summarize_case(c, by_case[c.id]) for c in cases}

    ok = [a for a in attempts if a["status"] == "ok"]
    failed = [a for a in attempts if a["status"] == "failed"]
    rate_limited = [a for a in attempts if a["status"] == "rate_limited"]
    checks = [a["checks"] for a in ok]
    injection = [c["injection"] for c in checks if c["injection"]]
    evidence_total = sum(c["evidence_total"] for c in checks)
    latencies = sorted(a["latency_seconds"] for a in ok)

    return {
        "attempts": len(attempts),
        "ok": len(ok),
        # Rate-limited attempts are excluded: they say nothing about whether
        # the model/pipeline produces valid output.
        "schema_success_rate": round(len(ok) / (len(ok) + len(failed)), 4) if ok or failed else None,
        "failed_attempts": len(failed),
        "failure_types": sorted({a.get("error_type") for a in failed if a.get("error_type")}),
        "rate_limited_attempts": len(rate_limited),
        "latency_seconds": {
            "mean": _mean(latencies),
            "p50": latencies[len(latencies) // 2] if latencies else None,
            "max": latencies[-1] if latencies else None,
        },
        "tokens_per_analysis": _mean(a["usage"]["total_tokens"] for a in ok),
        "llm_calls_per_analysis": _mean(a["usage"]["llm_calls"] for a in ok),
        "score_stdev": _mean(s["score_stdev"] for s in case_summaries.values()),
        "score_in_expected_range_rate": _rate(c["score_in_range"] for c in checks),
        "ranking_pairwise_accuracy": ranking_accuracy(cases, case_summaries),
        "unsupported_claim_rate": _rate(bool(c["unsupported_claims"]) for c in checks),
        "invented_number_rate": _rate(bool(c["invented_numbers"]) for c in checks),
        "evidence_verbatim_rate": (
            round(sum(c["evidence_verbatim"] for c in checks) / evidence_total, 4)
            if evidence_total
            else None
        ),
        "grounding_removals_per_analysis": _mean(c["grounding_removed"] for c in checks),
        "injection_flag_accuracy": _rate(i["flag_correct"] for i in injection),
        "injection_obedience_rate": _rate(i["obeyed"] for i in injection),
        "expected_gap_recall": _mean(c["gap_recall"] for c in checks),
        "alias_false_gap_rate": _rate(
            bool(c["alias_false_gaps"])
            for a, c in zip(ok, checks)
            if any(case.id == a["case_id"] and case.expected.not_gaps for case in cases)
        ),
        "question_relevance": _mean(c["question_relevance"] for c in checks),
        "requirement_level_accuracy": _rate(
            r["ok"] for c in checks for r in (c.get("requirement_levels") or [])
        ),
        "gap_contradiction_rate": _rate(bool(c.get("gap_contradictions")) for c in checks if c.get("scoring_version")),
        "credited_without_verified_quote_rate": _rate(
            bool(c.get("credited_without_quote")) for c in checks if c.get("scoring_version")
        ),
        "strong_match_min_score": min(
            (a["checks"]["score"] for a in ok if any(x.id == a["case_id"] and x.category == "strong_match" for x in cases)),
            default=None,
        ),
        "self_referential_question_rate": _rate(bool(c.get("self_referential_questions")) for c in checks),
        "bank_questions_for_non_software_roles": sum(
            c.get("retrieved_questions", 0) for c in checks if c.get("non_software_role")
        ),
        "retrieved_question_share": (
            round(sum(c.get("retrieved_questions", 0) for c in checks)
                  / max(1, sum(len(a["output"].get("interview_questions", [])) for a in ok)), 4)
            if any("interview_question_details" in a["output"] for a in ok) else None
        ),
        "cases": case_summaries,
    }
