"""Deterministic analysis helpers and the tool the analysis agent can call.

score_keyword_coverage is deterministic (no LLM involved). It is computed by
the server from the original resume/job description *before* the LLM call and
passed to the model as data - it is deliberately not an agent tool, so the
model can't feed it altered text or skip it.

retrieve_interview_questions wraps the RAG retriever and remains a real agent
tool: the model decides which topics to look up.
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


MAX_REPORTED_TERMS = 40


def keyword_analysis(resume_text: str, job_description: str) -> dict:
    """The keyword-coverage score plus the matched/missing terms behind it,
    computed from the original texts. Same algorithm as
    score_keyword_coverage (not redesigned here)."""
    jd_keywords = _tokenize(job_description)
    resume_words = _tokenize(resume_text)
    matched = jd_keywords & resume_words
    return {
        "coverage_percent": score_keyword_coverage(resume_text, job_description),
        "matched_terms": sorted(matched)[:MAX_REPORTED_TERMS],
        "missing_terms": sorted(jd_keywords - resume_words)[:MAX_REPORTED_TERMS],
    }


# Bounds on model-supplied tool arguments (each topic ends up in an embedding
# request, so unbounded input would be a cost/latency problem).
MAX_TOPICS = 10
MAX_TOPIC_LENGTH = 100


class ToolArgumentError(ValueError):
    """Model supplied tool arguments that don't match the tool's contract."""


def validate_retrieval_topics(arguments: dict) -> list[str]:
    topics = arguments.get("topics") if isinstance(arguments, dict) else None
    if isinstance(topics, str):
        topics = [topics]
    if not isinstance(topics, list) or not topics:
        raise ToolArgumentError("'topics' must be a non-empty list of strings.")
    cleaned = [t.strip()[:MAX_TOPIC_LENGTH] for t in topics if isinstance(t, str) and t.strip()]
    if not cleaned:
        raise ToolArgumentError("'topics' must contain at least one non-empty string.")
    return cleaned[:MAX_TOPICS]


UNSUPPORTED_ROLE_NOTE = (
    "This role is outside the question bank's domains (software, backend, frontend, "
    "full-stack, AI engineering, QA, DevOps, security), so no bank questions are "
    "returned. Write role-specific questions based on the job requirements and the "
    "candidate's gaps, and mark them as generated."
)
NO_MATCH_NOTE = (
    "No bank question was relevant enough for these topics. Write role-specific "
    "questions and mark them as generated."
)


def retrieve_interview_questions(
    topics: list[str], profile: "rag_service.RetrievalProfile | None" = None
) -> dict:
    """Relevant bank questions for the topics, filtered by the role profile
    (domain, seniority) the server computed from the job description and the
    candidate's evidence. Returns ids so the final answer can cite them."""
    if profile is None:  # no request context: search all supported domains
        profile = rag_service.RetrievalProfile(domains=list(rag_service.SUPPORTED_DOMAINS))
    result = {"role_domains": profile.domains, "questions": []}
    if not profile.supported:
        result["note"] = UNSUPPORTED_ROLE_NOTE
        return result
    found = rag_service.retrieve(topics, profile)
    result["questions"] = [{"id": q["id"], "question": q["question"]} for q in found]
    if not found:
        result["note"] = NO_MATCH_NOTE
    return result


TOOLS = [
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
    "retrieve_interview_questions": lambda arguments, profile=None: retrieve_interview_questions(
        validate_retrieval_topics(arguments), profile
    ),
}
