"""Tests for the deterministic score_keyword_coverage tool."""
from app.services.tools import score_keyword_coverage


def test_full_keyword_coverage():
    jd = "Looking for a Python engineer with FastAPI and Docker experience."
    resume = "I have worked as a Python engineer building services with FastAPI and Docker."

    score = score_keyword_coverage(resume, jd)

    assert score == 100.0


def test_partial_keyword_coverage():
    jd = "Looking for a Python engineer with FastAPI and Docker experience."
    resume = "I have built services with Python only."

    score = score_keyword_coverage(resume, jd)

    assert 0 < score < 100


def test_no_keyword_coverage():
    jd = "Looking for a Python engineer with FastAPI and Docker experience."
    resume = "I enjoy painting and hiking on weekends."

    score = score_keyword_coverage(resume, jd)

    assert score == 0.0


# --- keyword_analysis (server-side, not an agent tool) and the agent's tools ---
import pytest

from app.services import tools
from tests.synthetic_data import JOB_DESCRIPTION, RESUME


def test_keyword_analysis_matches_score_and_lists_terms():
    result = tools.keyword_analysis(RESUME, JOB_DESCRIPTION)

    assert result["coverage_percent"] == score_keyword_coverage(RESUME, JOB_DESCRIPTION)
    assert "fastapi" in result["matched_terms"]
    assert "kubernetes" in result["missing_terms"]
    assert not set(result["matched_terms"]) & set(result["missing_terms"])


def test_keyword_analysis_term_lists_are_bounded():
    huge_jd = " ".join(f"skill{i}" for i in range(500))

    result = tools.keyword_analysis("resume", huge_jd)

    assert len(result["missing_terms"]) == tools.MAX_REPORTED_TERMS


def test_only_retrieval_is_exposed_as_agent_tool():
    assert [t["function"]["name"] for t in tools.TOOLS] == ["retrieve_interview_questions"]
    assert set(tools.TOOL_FUNCTIONS) == {"retrieve_interview_questions"}


@pytest.mark.parametrize(
    "arguments, expected",
    [
        ({"topics": ["python", " cloud "]}, ["python", "cloud"]),
        ({"topics": "python"}, ["python"]),
        ({"topics": ["python", 5, None, ""]}, ["python"]),
    ],
)
def test_validate_retrieval_topics_normalizes(arguments, expected):
    assert tools.validate_retrieval_topics(arguments) == expected


@pytest.mark.parametrize(
    "arguments", [{}, {"topics": []}, {"topics": 7}, {"topics": [1, 2]}, ["python"], None]
)
def test_validate_retrieval_topics_rejects_invalid(arguments):
    with pytest.raises(tools.ToolArgumentError):
        tools.validate_retrieval_topics(arguments)
