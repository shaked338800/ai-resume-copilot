"""Interview-question retrieval (RAG) over a small curated bank.

No vector database: ~100 questions are embedded with Gemini in
RETRIEVAL_DOCUMENT mode and shipped as a precomputed, versioned file next to the
bank (interview_question_embeddings.json, float16). Gemini's free tier allows
100 embedded texts per minute, so embedding the bank on every server start is
not viable. Queries are embedded per tool call in RETRIEVAL_QUERY mode.
Retrieval is:

1. Role profile (deterministic, no LLM): the job's domains (backend, frontend,
   full-stack, AI engineering, QA, DevOps, security) from its title and
   required skills, plus seniority. A role outside these domains is
   unsupported: no bank questions are returned, so the model writes
   role-specific questions instead of receiving unrelated technical ones.
2. Filter the bank by domain (plus general software questions) and seniority.
3. Rank by cosine similarity between the query and each question, plus a small
   boost when the question's skill tags match the candidate's gaps,
   demonstrated skills or the requested topics.
4. Keep only questions whose similarity clears RELEVANCE_THRESHOLD, at most
   MAX_GENERAL general/behavioral questions, and at most k overall.
"""
import base64
import hashlib
import json
import math
import re
import struct
import time
from dataclasses import dataclass, field
from pathlib import Path

import litellm

from app import config
from app.services import skills

CORPUS_PATH = Path(__file__).resolve().parent.parent / "data" / "interview_questions.json"
EMBEDDINGS_PATH = CORPUS_PATH.with_name("interview_question_embeddings.json")

EMBEDDING_DIMENSIONS = 768  # Gemini supports reduced output dimensionality
DOCUMENT_TASK, QUERY_TASK = "RETRIEVAL_DOCUMENT", "RETRIEVAL_QUERY"
# Gemini's free tier counts each text as one request (100/minute), so batches
# are kept small and paced when building the precomputed file.
EMBED_BATCH_SIZE = 50

# Calibrated on the labelled cases in evals/dataset/retrieval_cases.json
# (see docs/retrieval.md): the lowest similarity at which retrieved questions
# were still predominantly relevant. Questions below it are not returned.
RELEVANCE_THRESHOLD = 0.60
SKILL_MATCH_BOOST = 0.05
MAX_GENERAL = 2
DEFAULT_K = 5

SUPPORTED_DOMAINS = ("backend", "frontend", "fullstack", "ai_engineering", "qa", "devops", "security")

_TITLE_DOMAINS = {
    "backend": r"back[- ]?end|server[- ]side|\bapi\b|services? engineer",
    "frontend": r"front[- ]?end|\bui\b|react (developer|engineer)|web designer",
    "fullstack": r"full[- ]?stack|web developer",
    "ai_engineering": r"\bai\b|\bml\b|machine learning|\bllm\b|deep learning",
    "qa": r"\bqa\b|quality assurance|\btest(ing)? (engineer|automation)|\bsdet\b",
    "devops": r"devops|platform engineer|\bsre\b|site reliability|infrastructure|cloud engineer",
    "security": r"security|appsec|penetration|cyber|\bsoc\b",
}
_GENERIC_SOFTWARE_TITLE = r"software|developer|programmer|engineer"

_SKILL_DOMAINS = {
    "backend": {"django", "fastapi", "flask", "node.js", "postgresql", "mysql", "mongodb", "redis", "rest api",
                "grpc", "kafka", "message queue", "go", "java", "kotlin", "c#", "rabbitmq", "celery", "sql server"},
    "frontend": {"react", "vue", "angular", "svelte", "css", "html", "accessibility", "storybook", "next.js",
                 "typescript", "javascript", "sass", "tailwind"},
    "devops": {"kubernetes", "terraform", "docker", "helm", "aws", "gcp", "azure", "ci/cd", "github actions",
               "jenkins", "gitlab ci", "prometheus", "grafana", "linux", "service mesh", "istio", "linkerd"},
    "qa": {"pytest", "cypress", "playwright", "selenium", "jest", "unittest"},
    "ai_engineering": {"pytorch", "tensorflow", "scikit-learn", "machine learning"},
}
# A domain is inferred from skills when at least this many required skills point to it.
MIN_SKILL_HITS = 2

_SENIOR = re.compile(r"\b(senior|sr\.?|staff|principal|lead|head of)\b", re.IGNORECASE)
_JUNIOR = re.compile(r"\b(junior|jr\.?|entry[- ]level|graduate|intern(ship)?|trainee)\b", re.IGNORECASE)
SENIOR_YEARS = 5


@dataclass
class RetrievalProfile:
    """Deterministic context for retrieval, computed before the LLM call."""

    domains: list[str] = field(default_factory=list)  # empty = unsupported role
    seniority: str = "mid"  # junior | mid | senior
    gap_skills: list[str] = field(default_factory=list)
    demonstrated_skills: list[str] = field(default_factory=list)
    title: str = ""

    @property
    def supported(self) -> bool:
        return bool(self.domains)


def build_profile(job_title: str, required_skills: list[str], min_years: float | None,
                  gap_skills: list[str], demonstrated_skills: list[str]) -> RetrievalProfile:
    domains = [d for d, pattern in _TITLE_DOMAINS.items() if re.search(pattern, job_title, re.IGNORECASE)]
    for domain, domain_skills in _SKILL_DOMAINS.items():
        hits = len(set(required_skills) & domain_skills)
        if hits >= MIN_SKILL_HITS and domain not in domains:
            domains.append(domain)
    if not domains and re.search(_GENERIC_SOFTWARE_TITLE, job_title, re.IGNORECASE) and any(
        s in set().union(*_SKILL_DOMAINS.values()) for s in required_skills
    ):
        domains = ["backend"]  # a generic software role with some known tech skills
    if "fullstack" in domains:
        domains += [d for d in ("frontend", "backend") if d not in domains]

    seniority = "mid"
    if _SENIOR.search(job_title) or (min_years is not None and min_years >= SENIOR_YEARS):
        seniority = "senior"
    elif _JUNIOR.search(job_title):
        seniority = "junior"
    return RetrievalProfile(domains, seniority, list(gap_skills), list(demonstrated_skills), job_title)


# --- bank and embeddings ------------------------------------------------------------------

_bank: list[dict] | None = None
_bank_embeddings: list[list[float]] | None = None
_query_cache: dict[str, list[float]] = {}


def load_corpus() -> list[dict]:
    global _bank
    if _bank is None:
        _bank = json.loads(CORPUS_PATH.read_text())["questions"]
    return _bank


def _embed(texts: list[str], task_type: str) -> list[list[float]]:
    vectors = []
    for start in range(0, len(texts), EMBED_BATCH_SIZE):
        response = litellm.embedding(
            model=config.EMBEDDING_MODEL,
            input=texts[start:start + EMBED_BATCH_SIZE],
            task_type=task_type,
            dimensions=EMBEDDING_DIMENSIONS,
            timeout=config.EMBEDDING_TIMEOUT_SECONDS,
        )
        vectors.extend(item["embedding"] for item in response.data)
    return vectors


def embeddings_key(texts: list[str]) -> str:
    """Version key for bank embeddings: any change to the model, task type,
    dimensions or question texts produces a new key."""
    payload = json.dumps([config.EMBEDDING_MODEL, DOCUMENT_TASK, EMBEDDING_DIMENSIONS, texts])
    return hashlib.sha256(payload.encode()).hexdigest()


def _pack(vectors: list[list[float]]) -> str:
    flat = [x for v in vectors for x in v]
    return base64.b64encode(struct.pack(f"<{len(flat)}e", *flat)).decode()


def _unpack(data: str, count: int, dims: int) -> list[list[float]]:
    flat = struct.unpack(f"<{count * dims}e", base64.b64decode(data))
    return [list(flat[i * dims:(i + 1) * dims]) for i in range(count)]


def load_embeddings_file(texts: list[str]) -> list[list[float]] | None:
    """Precomputed bank embeddings, or None if missing or stale."""
    try:
        stored = json.loads(EMBEDDINGS_PATH.read_text())
    except (OSError, ValueError):
        return None
    if stored.get("key") != embeddings_key(texts) or stored.get("count") != len(texts):
        return None
    return _unpack(stored["data"], stored["count"], stored["dimensions"])


def build_embeddings_file(sleep=time.sleep, pause_seconds: float = 61.0) -> Path:
    """(Re)generates the precomputed bank embeddings, pacing batches to stay
    within Gemini's free-tier per-minute limit. Run after editing the bank:
    python -m evals embed-bank"""
    texts = [item["question"] for item in load_corpus()]
    vectors = []
    for start in range(0, len(texts), EMBED_BATCH_SIZE):
        if start:
            sleep(pause_seconds)
        vectors.extend(_embed(texts[start:start + EMBED_BATCH_SIZE], DOCUMENT_TASK))
    EMBEDDINGS_PATH.write_text(json.dumps({
        "key": embeddings_key(texts),
        "model": config.EMBEDDING_MODEL,
        "task_type": DOCUMENT_TASK,
        "dimensions": EMBEDDING_DIMENSIONS,
        "count": len(texts),
        "dtype": "float16-le-base64",
        "data": _pack(vectors),
    }))
    return EMBEDDINGS_PATH


def _get_corpus_embeddings() -> list[list[float]]:
    """In memory, then the precomputed file; only if that is missing or stale
    (bank edited without regenerating) does it fall back to the API."""
    global _bank_embeddings
    if _bank_embeddings is None:
        texts = [item["question"] for item in load_corpus()]
        _bank_embeddings = load_embeddings_file(texts) or _embed(texts, DOCUMENT_TASK)
    return _bank_embeddings


def _embed_query(query: str) -> list[float]:
    if query not in _query_cache:
        if len(_query_cache) > 256:
            _query_cache.clear()
        _query_cache[query] = _embed([query], QUERY_TASK)[0]
    return _query_cache[query]


def cosine_similarity(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


# --- retrieval ------------------------------------------------------------------------------


def _eligible(item: dict, profile: RetrievalProfile) -> bool:
    if not (set(item["domains"]) & (set(profile.domains) | {"general"})):
        return False
    level = item.get("seniority", "any")
    if profile.seniority == "junior" and level == "senior":
        return False
    if profile.seniority == "senior" and level == "junior":
        return False
    return True


def build_query(topics: list[str], profile: RetrievalProfile) -> str:
    parts = [profile.title] if profile.title else []
    parts.append("Topics: " + ", ".join(topics))
    if profile.gap_skills:
        parts.append("Skill gaps: " + ", ".join(profile.gap_skills))
    return ". ".join(parts)


def rank(topics: list[str], profile: RetrievalProfile) -> list[dict]:
    """Every eligible bank question with its similarity and boosted score,
    best first. [] for unsupported roles (no embedding call is made)."""
    if not profile.supported:
        return []
    bank = load_corpus()
    candidates = [(i, item) for i, item in enumerate(bank) if _eligible(item, profile)]
    if not candidates:
        return []
    embeddings = _get_corpus_embeddings()
    query_vector = _embed_query(build_query(topics, profile))
    topic_skills = {m.canonical for t in topics for m in skills.find_mentions(t)}
    focus = set(profile.gap_skills) | set(profile.demonstrated_skills) | topic_skills
    ranked = []
    for index, item in candidates:
        similarity = cosine_similarity(query_vector, embeddings[index])
        boost = SKILL_MATCH_BOOST if set(item["skills"]) & focus else 0.0
        ranked.append({**item, "similarity": round(similarity, 4), "score": round(similarity + boost, 4)})
    ranked.sort(key=lambda entry: entry["score"], reverse=True)
    return ranked


def select(ranked: list[dict], threshold: float = RELEVANCE_THRESHOLD, k: int = DEFAULT_K) -> list[dict]:
    """Threshold on raw similarity (the boost only reorders), at most
    MAX_GENERAL general questions, at most k in total."""
    results, general = [], 0
    for item in ranked:
        if item["similarity"] < threshold:
            continue
        is_general = item["domains"] == ["general"]
        if is_general and general >= MAX_GENERAL:
            continue
        general += is_general
        results.append({"id": item["id"], "question": item["question"], "topic": item["topic"],
                        "similarity": item["similarity"]})
        if len(results) == k:
            break
    return results


def retrieve(topics: list[str], profile: RetrievalProfile, k: int = DEFAULT_K) -> list[dict]:
    """Relevant bank questions as {id, question, topic, similarity}; [] for
    unsupported roles or when nothing clears the threshold."""
    return select(rank(topics, profile), RELEVANCE_THRESHOLD, k)
