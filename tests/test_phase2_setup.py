from __future__ import annotations

from pathlib import Path
from typing import Any

from copilot import config


def test_P3_get_embeddings_uses_configured_gemini_dimensions(
    monkeypatch: Any,
) -> None:
    calls: list[dict[str, Any]] = []

    class FakeEmbeddings:
        def __init__(self, **kwargs: Any) -> None:
            calls.append(kwargs)

    monkeypatch.setattr(config, "GoogleGenerativeAIEmbeddings", FakeEmbeddings, raising=False)
    monkeypatch.setenv("GOOGLE_API_KEY", "test-google-key")
    monkeypatch.setenv("EMBEDDING_MODEL", "gemini-embedding-001")
    monkeypatch.setenv("EMBEDDING_DIM", "768")

    embeddings = config.get_embeddings()

    assert isinstance(embeddings, FakeEmbeddings)
    assert calls == [
        {
            "model": "gemini-embedding-001",
            "output_dimensionality": 768,
            "google_api_key": "test-google-key",
        }
    ]


def test_P3_get_vector_client_uses_configured_pinecone_key(
    monkeypatch: Any,
) -> None:
    calls: list[dict[str, str]] = []

    class FakePinecone:
        def __init__(self, **kwargs: str) -> None:
            calls.append(kwargs)

    monkeypatch.setattr(config, "Pinecone", FakePinecone, raising=False)
    monkeypatch.setenv("PINECONE_API_KEY", "test-pinecone-key")

    client = config.get_vector_client()

    assert isinstance(client, FakePinecone)
    assert calls == [{"api_key": "test-pinecone-key"}]


def test_P4_fake_embeddings_and_memory_vector_store_are_offline() -> None:
    from tests.fakes import fake_embeddings, memory_vector_store

    embeddings = fake_embeddings()
    store = memory_vector_store(embeddings)

    first = embeddings.embed_query("delivery fee")
    same = embeddings.embed_query("delivery fee")
    other = embeddings.embed_query("refund policy")

    assert len(first) == 64
    assert first == same
    assert first != other
    assert store is not None


def test_P3_rag_setup_prints_embedding_dimension_and_pinecone_status(
    monkeypatch: Any,
    capsys: Any,
) -> None:
    class FakeEmbeddings:
        def embed_query(self, text: str) -> list[float]:
            return [0.0] * 768

    monkeypatch.setattr(config, "get_embeddings", lambda: FakeEmbeddings())
    monkeypatch.setattr(config, "get_vector_client", lambda: object())

    config._check_rag_setup()

    assert capsys.readouterr().out == "Embedding length: 768\nPinecone OK\n"


def test_P5_database_path_is_ignored_without_local_vector_database() -> None:
    gitignore = Path(".gitignore").read_text(encoding="utf-8")

    assert "db/" in gitignore.splitlines()
    assert "qdrant_data/" not in gitignore.splitlines()
