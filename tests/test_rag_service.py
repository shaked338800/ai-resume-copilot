"""Tests for rag_service, using a small fake corpus and mocked embeddings so no
real API call happens."""
from app.services import rag_service


def _fake_embedding_response(vectors: list[list[float]]):
    return type("FakeResponse", (), {"data": [{"embedding": v} for v in vectors]})()


def test_retrieve_questions_returns_top_k_by_similarity(monkeypatch):
    fake_corpus = [
        {"topic": "python", "question": "Q_PYTHON"},
        {"topic": "cloud", "question": "Q_CLOUD"},
        {"topic": "behavioral", "question": "Q_BEHAVIORAL"},
    ]
    vectors_by_text = {
        "Q_PYTHON": [1.0, 0.0],
        "Q_CLOUD": [0.0, 1.0],
        "Q_BEHAVIORAL": [-1.0, 0.0],
        "query about python": [0.9, 0.1],
    }

    monkeypatch.setattr(rag_service, "_corpus", None)
    monkeypatch.setattr(rag_service, "_corpus_embeddings", None)
    monkeypatch.setattr(rag_service, "load_corpus", lambda: fake_corpus)
    monkeypatch.setattr(
        rag_service.litellm,
        "embedding",
        lambda model, input, **kwargs: _fake_embedding_response([vectors_by_text[t] for t in input]),
    )

    result = rag_service.retrieve_questions("query about python", k=2)

    assert result == ["Q_PYTHON", "Q_CLOUD"]


def test_cosine_similarity_identical_vectors_is_one():
    assert rag_service.cosine_similarity([1.0, 2.0, 3.0], [1.0, 2.0, 3.0]) == 1.0


def test_cosine_similarity_orthogonal_vectors_is_zero():
    assert rag_service.cosine_similarity([1.0, 0.0], [0.0, 1.0]) == 0.0
