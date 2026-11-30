"""Offline tests for interview-question retrieval: role profiling, domain and
seniority filtering, threshold, provenance, the question bank and the
precomputed embeddings file. Embeddings are faked; no API calls."""
import json
import re

import pytest

from app.services import ai_service, rag_service, tools
from evals.retrieval import SELF_REFERENCE_RE, load_cases, profile_for

BANK = rag_service.load_corpus()


# --- question bank ----------------------------------------------------------------------


def test_bank_entries_are_valid():
    from app.services import skills

    ids = [q["id"] for q in BANK]
    assert len(ids) == len(set(ids))
    for q in BANK:
        assert set(q["domains"]) <= set(rag_service.SUPPORTED_DOMAINS) | {"general"}
        assert q["seniority"] in {"junior", "mid", "senior", "any"}
        assert all(s in skills.SKILLS for s in q["skills"])


def test_bank_has_no_self_referential_questions():
    offenders = [q["question"] for q in BANK if re.search(SELF_REFERENCE_RE, q["question"], re.IGNORECASE)]
    assert offenders == []


def test_bank_covers_priority_domains():
    covered = {d for q in BANK for d in q["domains"]}
    assert {"backend", "frontend", "fullstack", "ai_engineering", "qa", "devops", "security", "general"} <= covered


def test_precomputed_embeddings_match_the_current_bank():
    """Fails if the bank was edited without regenerating the embeddings
    (python -m evals embed-bank)."""
    vectors = rag_service.load_embeddings_file([q["question"] for q in BANK])
    assert vectors is not None and len(vectors) == len(BANK)
    assert len(vectors[0]) == rag_service.EMBEDDING_DIMENSIONS


def test_stale_embeddings_file_is_rejected():
    texts = [q["question"] for q in BANK]
    assert rag_service.load_embeddings_file(texts[:-1] + ["an edited question?"]) is None


def test_embedding_pack_roundtrip():
    vectors = [[0.5, -0.25, 0.125], [1.0, 0.0, -1.0]]
    assert rag_service._unpack(rag_service._pack(vectors), 2, 3) == vectors


# --- role profile ---------------------------------------------------------------------


@pytest.mark.parametrize(
    "title, skills, years, domains, seniority",
    [
        ("Backend Engineer (Python)", ["django", "postgresql"], 3, ["backend"], "mid"),
        ("Senior Platform Engineer", ["kubernetes", "terraform"], 8, ["devops"], "senior"),
        ("Junior Machine Learning Engineer", ["pytorch"], None, ["ai_engineering"], "junior"),
        ("Full-Stack Developer", ["react", "node.js"], None, ["fullstack", "frontend", "backend"], "mid"),
        ("QA Automation Engineer", ["cypress"], None, ["qa"], "mid"),
        ("Application Security Engineer", [], None, ["security"], "mid"),
        ("Registered Nurse - Intensive Care Unit", ["rn license", "bls"], 2, [], "mid"),
        ("Data Analyst", ["sql", "excel", "tableau"], None, [], "mid"),
        ("Data Engineer", ["python", "sql", "airflow"], 4, [], "mid"),
    ],
)
def test_build_profile(title, skills, years, domains, seniority):
    profile = rag_service.build_profile(title, skills, years, [], [])
    assert profile.domains == domains
    assert profile.seniority == seniority


def test_skills_can_imply_a_domain_without_a_title_keyword():
    profile = rag_service.build_profile("Engineer", ["react", "typescript", "css"], None, [], [])
    assert "frontend" in profile.domains


# --- ranking with fake embeddings ----------------------------------------------------------


@pytest.fixture
def fake_embeddings(monkeypatch):
    """Each bank question gets a unit vector on its first domain's axis; the
    query vector is set per test."""
    axes = ["general", *rag_service.SUPPORTED_DOMAINS]
    bank_vectors = [[1.0 if axes.index(q["domains"][0]) == i else 0.0 for i in range(len(axes))] for q in BANK]
    monkeypatch.setattr(rag_service, "_bank_embeddings", bank_vectors)
    query = {"vector": [0.0] * len(axes)}

    def set_query(**weights):
        query["vector"] = [weights.get(axis, 0.0) for axis in axes]

    monkeypatch.setattr(rag_service, "_embed_query", lambda text: query["vector"])
    return set_query


def test_unsupported_role_returns_nothing_without_embedding_calls(monkeypatch):
    def fail(*args, **kwargs):
        raise AssertionError("no embedding call expected")

    monkeypatch.setattr(rag_service, "_embed_query", fail)
    profile = rag_service.build_profile("Registered Nurse", ["rn license"], 2, [], [])
    assert rag_service.retrieve(["patient care"], profile) == []


def test_domain_filter_excludes_other_domains(fake_embeddings):
    fake_embeddings(frontend=0.9, security=0.95)  # security questions would win without filtering
    profile = rag_service.build_profile("Frontend Engineer", ["react"], None, [], [])
    results = rag_service.retrieve(["React"], profile)
    bank = {q["id"]: q for q in BANK}
    assert results and all(set(bank[r["id"]]["domains"]) & {"frontend", "general"} for r in results)


def test_threshold_drops_low_similarity(fake_embeddings):
    # Backend-axis questions get cosine 0.5/sqrt(1.25) ~ 0.45, below the threshold;
    # questions on the QA axis that are also tagged backend get ~0.89.
    fake_embeddings(backend=0.5, qa=1.0)
    profile = rag_service.build_profile("Backend Engineer", ["django", "postgresql"], 3, [], [])
    results = rag_service.retrieve(["testing"], profile)
    bank = {q["id"]: q for q in BANK}
    assert results
    assert all(r["similarity"] >= rag_service.RELEVANCE_THRESHOLD for r in results)
    assert not any(bank[r["id"]]["domains"][0] == "backend" for r in results)


def test_general_questions_are_capped(fake_embeddings):
    fake_embeddings(general=0.9)
    profile = rag_service.build_profile("Backend Engineer", ["django", "postgresql"], 3, [], [])
    results = rag_service.retrieve(["teamwork"], profile)
    bank = {q["id"]: q for q in BANK}
    assert sum(bank[r["id"]]["domains"] == ["general"] for r in results) <= rag_service.MAX_GENERAL


def test_seniority_filter(fake_embeddings):
    fake_embeddings(general=0.9, backend=0.9)
    bank = {q["id"]: q for q in BANK}
    junior = rag_service.build_profile("Junior Backend Developer", ["django", "postgresql"], None, [], [])
    senior = rag_service.build_profile("Senior Backend Engineer", ["django", "postgresql"], None, [], [])
    assert all(bank[q["id"]]["seniority"] != "senior" for q in rag_service.rank(["APIs"], junior))
    assert all(bank[q["id"]]["seniority"] != "junior" for q in rag_service.rank(["APIs"], senior))


def test_gap_skill_boost_reorders_but_threshold_uses_raw_similarity(fake_embeddings):
    fake_embeddings(devops=0.7)
    profile = rag_service.build_profile("Platform Engineer", ["kubernetes", "terraform"], None, ["terraform"], [])
    ranked = rag_service.rank(["infrastructure"], profile)
    top = ranked[0]
    assert "terraform" in top["skills"] and top["score"] == pytest.approx(top["similarity"] + rag_service.SKILL_MATCH_BOOST)


# --- tool interface and provenance ------------------------------------------------------------


def test_tool_reports_unsupported_role_with_note():
    profile = rag_service.build_profile("Sous Chef", [], None, [], [])
    result = tools.retrieve_interview_questions(["menu planning"], profile)
    assert result["questions"] == [] and result["role_domains"] == []
    assert "outside the question bank" in result["note"]


def test_question_provenance_is_verified_and_self_references_dropped():
    from app.schemas import LLMResumeAnalysis

    ctx = ai_service.AnalysisContext(
        resume_text="", job_description="", reference_date=None, requirements=[], lines=[],
        profile=None, injection_locations=[], lexical_coverage=0.0,
    )
    ctx.retrieved = {"be-rest-design": "How do you design a REST API so that other teams find it easy to consume?"}
    analysis = LLMResumeAnalysis(
        summary="A summary that is long enough.",
        interview_questions=[
            {"question": "How would you design REST APIs for the booking team?", "source": "be-rest-design"},
            {"question": "How do you tune PostgreSQL?", "source": "be-sql-indexes"},  # never retrieved
            {"question": "How would you scale this resume analyzer?", "source": "generated"},
            "Plain string question?",
        ],
    )
    details = ai_service._question_details(analysis, ctx)
    assert [(d.source, d.bank_id) for d in details] == [
        ("retrieved", "be-rest-design"), ("generated", None), ("generated", None),
    ]
    assert all("resume analyzer" not in d.question for d in details)


# --- labelled retrieval cases (offline structure checks) ----------------------------------------


def test_labelled_cases_profiles_match_expected_support():
    for case in load_cases():
        assert profile_for(case).supported == case["expect_supported"], case["id"]
