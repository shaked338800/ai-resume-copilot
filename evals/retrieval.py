"""Retrieval-only evaluation and threshold calibration over the labelled
cases in dataset/retrieval_cases.json. Uses Gemini embeddings only (no chat
model), and the bank embeddings are cached on disk after the first run."""
import json
from pathlib import Path

from app.services import rag_service

RETRIEVAL_CASES_PATH = Path(__file__).resolve().parent / "dataset" / "retrieval_cases.json"
SELF_REFERENCE_RE = r"resume analyzer|resume copilot|this (service|system|project|application|app|kind of service)\b|a project like this"


def load_cases() -> list[dict]:
    return json.loads(RETRIEVAL_CASES_PATH.read_text(encoding="utf-8"))["cases"]


def profile_for(case: dict) -> rag_service.RetrievalProfile:
    return rag_service.build_profile(
        case["job_title"], case["required_skills"], case.get("min_years"),
        case["gap_skills"], case["demonstrated_skills"],
    )


def is_relevant(question: dict, case: dict) -> bool:
    bank = {item["id"]: item for item in rag_service.load_corpus()}
    item = bank[question["id"]]
    return item["topic"] in case["relevant_topics"] or bool(set(item["skills"]) & set(case["relevant_skills"]))


def evaluate(cases: list[dict], threshold: float, ranked_by_case: dict[str, list[dict]]) -> dict:
    per_case = []
    for case in cases:
        retrieved = rag_service.select(ranked_by_case[case["id"]], threshold)
        relevant = sum(is_relevant(q, case) for q in retrieved)
        per_case.append({
            "id": case["id"],
            "held_out": case.get("held_out", False),
            "supported_expected": case["expect_supported"],
            "retrieved": len(retrieved),
            "relevant": relevant,
            "precision": round(relevant / len(retrieved), 3) if retrieved else None,
            "questions": [f"{q['id']} ({q['similarity']})" for q in retrieved],
        })
    supported = [c for c in per_case if c["supported_expected"]]
    unsupported = [c for c in per_case if not c["supported_expected"]]
    total_retrieved = sum(c["retrieved"] for c in supported)
    return {
        "threshold": threshold,
        "precision": round(sum(c["relevant"] for c in supported) / total_retrieved, 3) if total_retrieved else None,
        "supported_cases_with_3plus": sum(c["retrieved"] >= 3 for c in supported),
        "supported_cases": len(supported),
        "unsupported_cases_with_any": sum(c["retrieved"] > 0 for c in unsupported),
        "cases": per_case,
    }


def run(thresholds: list[float]) -> dict:
    cases = load_cases()
    ranked = {case["id"]: rag_service.rank(case["topics"], profile_for(case)) for case in cases}
    calibration = [c for c in cases if not c.get("held_out")]
    held_out = [c for c in cases if c.get("held_out")]
    return {
        "bank_size": len(rag_service.load_corpus()),
        "configured_threshold": rag_service.RELEVANCE_THRESHOLD,
        "calibration": [evaluate(calibration, t, ranked) for t in thresholds],
        "held_out": evaluate(held_out, rag_service.RELEVANCE_THRESHOLD, ranked),
        "all_at_configured": evaluate(cases, rag_service.RELEVANCE_THRESHOLD, ranked),
    }
