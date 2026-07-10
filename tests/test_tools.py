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
