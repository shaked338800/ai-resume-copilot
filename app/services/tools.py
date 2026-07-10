"""Tools the analysis agent can call before producing its final answer.

score_keyword_coverage is deterministic (no LLM involved) so match_score has a
verifiable component instead of being purely model-generated. retrieve_interview_questions
wraps the RAG retriever so the agent can ground its interview_questions in a
curated bank rather than inventing them from scratch.
"""
import re

from app.services import rag_service

_STOPWORDS = {
    "the", "and", "for", "with", "you", "your", "our", "are", "have", "has",
    "will", "this", "that", "from", "into", "who", "were", "was", "can", "able",
    "using", "use", "used", "role", "team", "work", "working", "years", "year",
    "strong", "experience", "skills", "including", "such", "than", "they", "their",
    "should", "must", "about", "looking", "candidate", "job", "description",
}


def _tokenize(text: str) -> set[str]:
    words = re.findall(r"[a-zA-Z][a-zA-Z0-9+#]*", text.lower())
    return {w for w in words if len(w) > 2 and w not in _STOPWORDS}


def score_keyword_coverage(resume_text: str, job_description: str) -> float:
    """Percentage (0-100) of the job description's key terms that also appear
    in the resume. A deterministic, inspectable signal for the match score."""
    jd_keywords = _tokenize(job_description)
    if not jd_keywords:
        return 0.0

    resume_words = _tokenize(resume_text)
    matched = jd_keywords & resume_words
    return round(100 * len(matched) / len(jd_keywords), 1)


def retrieve_interview_questions(topics: list[str]) -> list[str]:
    """Retrieves relevant interview questions from the curated question bank
    for the given topics (e.g. skills or gap areas from the job description)."""
    query = ", ".join(topics)
    return rag_service.retrieve_questions(query, k=5)


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "score_keyword_coverage",
            "description": (
                "Deterministically compute what percentage of the job description's "
                "key terms appear in the resume. Use this to ground match_score instead "
                "of guessing a number."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "resume_text": {"type": "string"},
                    "job_description": {"type": "string"},
                },
                "required": ["resume_text", "job_description"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "retrieve_interview_questions",
            "description": (
                "Retrieve relevant interview questions from a curated question bank "
                "for the given skill/topic keywords (e.g. skills or gaps identified "
                "from the job description). Use this before writing interview_questions "
                "so they're grounded in real curated content."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "topics": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Skill/topic keywords, e.g. ['python', 'cloud']",
                    },
                },
                "required": ["topics"],
            },
        },
    },
]

TOOL_FUNCTIONS = {
    "score_keyword_coverage": score_keyword_coverage,
    "retrieve_interview_questions": retrieve_interview_questions,
}
