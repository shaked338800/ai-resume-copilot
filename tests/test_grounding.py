"""Tests for the server-side grounding checks that remove model claims the
original resume (or job description) doesn't support."""
import pytest

from app.schemas import LLMResumeAnalysis
from app.services.grounding import (
    evidence_supported,
    ground_analysis,
    keyword_in_job_description,
    normalize,
    unsupported_numbers,
    unsupported_terms,
)
from tests.synthetic_data import AUDIT_FABRICATED_BULLETS, JOB_DESCRIPTION, RESUME, llm_output

RESUME_NORM = normalize(RESUME)
REAL_EVIDENCE = "Built FastAPI microservices serving 2M requests/day with p95 latency under 120 ms"


def _ground(**overrides):
    analysis = LLMResumeAnalysis(**llm_output(**overrides))
    return ground_analysis(analysis, RESUME, JOB_DESCRIPTION)


def _bullet(bullet, evidence=REAL_EVIDENCE):
    return {"bullet": bullet, "evidence": evidence}


# --- evidence check ------------------------------------------------------------


def test_evidence_found_verbatim():
    assert evidence_supported(REAL_EVIDENCE, RESUME_NORM)


def test_evidence_tolerates_formatting_differences():
    reformatted = (
        "“built  FASTAPI microservices serving 2M requests/day\n"
        "with p95 latency under 120 ms”"
    )
    assert evidence_supported(reformatted, RESUME_NORM)


def test_evidence_fragments_joined_with_ellipsis():
    assert evidence_supported(
        "Designed PostgreSQL schemas ... cutting report time by 60%", RESUME_NORM
    )


@pytest.mark.parametrize(
    "evidence",
    [
        "Led the migration of all services to Kubernetes",  # invented
        "Built FastAPI microservices serving 5M requests/day",  # altered metric
        "Python",  # too short to be evidence
        "",
    ],
)
def test_evidence_not_in_resume_is_rejected(evidence):
    assert not evidence_supported(evidence, RESUME_NORM)


# --- claim check (independent of the evidence quote) -------------------------


@pytest.mark.parametrize("bullet", AUDIT_FABRICATED_BULLETS)
def test_real_fabricated_bullets_from_audit_are_flagged(bullet):
    assert unsupported_terms(bullet, RESUME_NORM) or unsupported_numbers(bullet, RESUME_NORM)


@pytest.mark.parametrize(
    "bullet",
    [
        "Built high-traffic FastAPI microservices handling 2M+ requests/day at sub‑120 ms "
        "p95 latency.",
        "Containerized Python services with Docker and shipped them to AWS ECS through CI/CD.",
        "Raised pytest coverage from 40% to 85% while maintaining Django apps.",
        "Integrated Stripe payments and third-party REST APIs.",
    ],
)
def test_honest_rephrasings_pass_claim_check(bullet):
    assert unsupported_terms(bullet, RESUME_NORM) == []
    assert unsupported_numbers(bullet, RESUME_NORM) == []


def test_unsupported_terms_handles_symbols_and_plurals():
    assert unsupported_terms("Built Node.js and C++ services", RESUME_NORM) == ["Node.js", "C++"]
    assert unsupported_terms("Worked with REST API and AWS S3 buckets", RESUME_NORM) == []


def test_fabricated_metric_is_flagged():
    assert unsupported_numbers("Cut report time by 75% for 3M users", RESUME_NORM) == ["75", "3"]


# --- ground_analysis: bullets ----------------------------------------------------


def test_grounded_bullets_are_kept_with_evidence():
    result, report = _ground()

    assert report.total_removed == 0
    assert len(result.tailored_bullet_points) == 2
    assert result.tailored_bullet_details[0].evidence == REAL_EVIDENCE
    # Frontend compatibility: plain strings, aligned with the details.
    assert all(isinstance(b, str) for b in result.tailored_bullet_points)
    assert result.tailored_bullet_points == [d.bullet for d in result.tailored_bullet_details]


def test_valid_evidence_does_not_vouch_for_added_technology():
    """The evidence quote is real, but the bullet adds Kubernetes and Helm."""
    result, report = _ground(
        tailored_bullet_points=[
            _bullet(
                "Built FastAPI microservices serving 2M requests/day on Kubernetes, "
                "deployed with Helm charts."
            )
        ]
    )

    assert result.tailored_bullet_points == []
    assert report.reasons == {"bullet_term_not_in_resume": 1}


def test_valid_evidence_does_not_vouch_for_inflated_metric():
    result, report = _ground(
        tailored_bullet_points=[
            _bullet("Built FastAPI microservices serving 20M requests/day under 50 ms p95 latency.")
        ]
    )

    assert result.tailored_bullet_points == []
    assert report.reasons == {"bullet_number_not_in_resume": 1}


def test_bullet_with_invented_evidence_is_removed():
    result, report = _ground(
        tailored_bullet_points=[
            _bullet("Led a platform migration.", evidence="Led the platform migration to the cloud")
        ]
    )

    assert result.tailored_bullet_points == []
    assert report.reasons == {"bullet_evidence_not_in_resume": 1}


def test_plain_string_bullet_without_evidence_is_removed():
    result, report = _ground(tailored_bullet_points=["Built FastAPI microservices."])

    assert result.tailored_bullet_points == []
    assert report.reasons == {"bullet_evidence_not_in_resume": 1}


# --- ground_analysis: strengths and keywords -----------------------------------


def test_strength_claiming_missing_skill_is_removed():
    result, report = _ground(
        strengths=[
            "4 years of Python backend development with FastAPI",
            "Production Kubernetes and Kafka experience",
            "Led a team of 12 engineers",
        ]
    )

    assert result.strengths == ["4 years of Python backend development with FastAPI"]
    assert report.removed_strengths == 2


def test_recommended_keywords_must_appear_in_job_description():
    result, report = _ground(
        recommended_keywords=["kubernetes", "OpenTelemetry", "Helm", "event-driven pipelines", "Rust"]
    )

    assert result.recommended_keywords == ["kubernetes", "OpenTelemetry", "event-driven pipelines"]
    assert report.removed_keywords == 2


def test_gaps_and_suggestions_may_mention_missing_skills():
    result, report = _ground()

    assert "No Kubernetes experience shown" in result.gaps
    assert any("Kubernetes" in s for s in result.resume_improvement_suggestions)
    assert report.total_removed == 0


def test_removed_count_is_reported_in_result():
    result, report = _ground(
        tailored_bullet_points=[_bullet(AUDIT_FABRICATED_BULLETS[0])],
        strengths=["Terraform expertise", "PostgreSQL schema design"],
        recommended_keywords=["Kubernetes", "Haskell"],
    )

    assert result.removed_unsupported_items == report.total_removed == 3


def test_keyword_matching_is_case_and_plural_tolerant():
    jd = normalize(JOB_DESCRIPTION)
    assert keyword_in_job_description("PROMETHEUS", jd)
    assert keyword_in_job_description("microservice", jd)
    assert not keyword_in_job_description("GraphQL", jd)
