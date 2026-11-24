"""Tiny RAG retriever: a static interview-question corpus, embedded via LiteLLM,
retrieved by cosine similarity. No vector DB needed at this scale (~35 items) —
embeddings are computed once per process, in memory, on first use."""
import json
import math
from pathlib import Path

import litellm

from app import config

CORPUS_PATH = Path(__file__).resolve().parent.parent / "data" / "interview_questions.json"

_corpus: list[dict] | None = None
_corpus_embeddings: list[list[float]] | None = None


def load_corpus() -> list[dict]:
    global _corpus
    if _corpus is None:
        _corpus = json.loads(CORPUS_PATH.read_text())
    return _corpus


def _embed(texts: list[str]) -> list[list[float]]:
    response = litellm.embedding(
        model=config.EMBEDDING_MODEL, input=texts, timeout=config.EMBEDDING_TIMEOUT_SECONDS
    )
    return [item["embedding"] for item in response.data]


def _get_corpus_embeddings() -> list[list[float]]:
    global _corpus_embeddings
    if _corpus_embeddings is None:
        corpus = load_corpus()
        _corpus_embeddings = _embed([item["question"] for item in corpus])
    return _corpus_embeddings


def cosine_similarity(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


def retrieve_questions(query: str, k: int = 5) -> list[str]:
    corpus = load_corpus()
    corpus_embeddings = _get_corpus_embeddings()
    query_embedding = _embed([query])[0]

    scored = [
        (cosine_similarity(query_embedding, embedding), item["question"])
        for embedding, item in zip(corpus_embeddings, corpus)
    ]
    scored.sort(key=lambda pair: pair[0], reverse=True)

    return [question for _, question in scored[:k]]
