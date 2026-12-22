from __future__ import annotations

from pathlib import Path

from langchain_core.documents import Document
from typing import Any


class FakeIndex:
    def __init__(self) -> None:
        self.documents: list[Document] = []
        self.delete_calls: list[dict[str, Any]] = []

    def delete(self, **kwargs: Any) -> None:
        self.delete_calls.append(kwargs)
        self.documents.clear()


class FakeIndexNames:
    def __init__(self, names: list[str]) -> None:
        self._names = names

    def names(self) -> list[str]:
        return list(self._names)


class FakePineconeClient:
    def __init__(self, names: list[str] | None = None) -> None:
        self.names = names or []
        self.index = FakeIndex()
        self.created: list[dict[str, Any]] = []
        self.opened: list[str] = []

    def list_indexes(self) -> FakeIndexNames:
        return FakeIndexNames(self.names)

    def create_index(self, **kwargs: Any) -> None:
        self.created.append(kwargs)
        self.names.append(kwargs["name"])

    def Index(self, name: str) -> FakeIndex:
        self.opened.append(name)
        return self.index


class FakePineconeVectorStore:
    instances: list[FakePineconeVectorStore] = []

    def __init__(self, **kwargs: Any) -> None:
        self.kwargs = kwargs
        self.index: FakeIndex = kwargs["index"]
        self.added: list[Document] = []
        self.results: list[tuple[Document, float]] = []
        self.error: Exception | None = None
        self.__class__.instances.append(self)

    def add_documents(self, documents: list[Document], ids: list[str]) -> list[str]:
        self.added.extend(documents)
        self.index.documents.extend(documents)
        return ids

    def similarity_search_with_score(self, query: str, k: int) -> list[tuple[Document, float]]:
        if self.error:
            raise self.error
        return self.results[:k]


def _fake_pinecone_vector_store(monkeypatch: Any) -> None:
    from copilot import knowledge

    FakePineconeVectorStore.instances.clear()
    monkeypatch.setattr(
        knowledge,
        "PineconeVectorStore",
        FakePineconeVectorStore,
        raising=False,
    )


def test_K1_load_help_pages_sets_file_and_title_metadata(tmp_path: Path) -> None:
    from copilot.knowledge import load_help_pages

    source = tmp_path / "07-refund-policy.md"
    source.write_text(
        "# Refund policy\n\n## Fresh items\nMilk can be refunded within one day.\n",
        encoding="utf-8",
    )

    pages = load_help_pages(tmp_path)

    assert len(pages) == 1
    assert pages[0] == Document(
        page_content="# Refund policy\n\n## Fresh items\nMilk can be refunded within one day.\n",
        metadata={"file": "07-refund-policy.md", "title": "Refund policy"},
    )


def test_K2a_split_pages_keeps_heading_and_source_metadata() -> None:
    from copilot.knowledge import split_pages

    page = Document(
        page_content="# Refund policy\n\n## Fresh items\nRefund milk within one day.\n\n"
        "## Electronics\nAsk for a refund within seven days.",
        metadata={"file": "07-refund-policy.md", "title": "Refund policy"},
    )

    chunks = split_pages([page])

    assert [chunk.metadata["heading"] for chunk in chunks] == [
        "Fresh items",
        "Electronics",
    ]
    assert all(chunk.metadata["file"] == "07-refund-policy.md" for chunk in chunks)
    assert all(chunk.metadata["title"] == "Refund policy" for chunk in chunks)
    assert [chunk.metadata["source"] for chunk in chunks] == [
        "Refund policy › Fresh items",
        "Refund policy › Electronics",
    ]


def test_K2b_split_pages_limits_long_chunks_and_overlaps_adjacent_chunks() -> None:
    from copilot.knowledge import split_pages

    text = " ".join(f"segment-{number:03d}" for number in range(80))
    page = Document(
        page_content=f"# Delivery\n\n## Delivery times\n{text}",
        metadata={"file": "03-delivery-times-and-fees.md", "title": "Delivery"},
    )

    chunks = split_pages([page], max_chars=120)

    assert len(chunks) > 1
    assert all(len(chunk.page_content) <= 120 for chunk in chunks)
    assert any(
        chunks[index].page_content[-20:] in chunks[index + 1].page_content
        for index in range(len(chunks) - 1)
    )


def test_K4b_build_index_creates_configured_serverless_cosine_index(
    monkeypatch: Any,
    tmp_path: Path,
) -> None:
    from copilot import knowledge

    _fake_pinecone_vector_store(monkeypatch)
    spec_calls: list[dict[str, str]] = []

    def fake_serverless_spec(**kwargs: str) -> dict[str, str]:
        spec_calls.append(kwargs)
        return kwargs

    monkeypatch.setattr(knowledge, "ServerlessSpec", fake_serverless_spec, raising=False)
    monkeypatch.setenv("PINECONE_CLOUD", "aws")
    monkeypatch.setenv("PINECONE_REGION", "us-east-1")
    page = tmp_path / "01-help.md"
    page.write_text("# Help\n\n## Delivery\nFast delivery.", encoding="utf-8")
    client = FakePineconeClient()

    class FakeEmbeddings:
        def embed_query(self, text: str) -> list[float]:
            return [0.0] * 768

    result = knowledge.build_index(
        client,
        FakeEmbeddings(),
        index_name="quickbasket-help",
        namespace="help-pages",
        folder=tmp_path,
    )

    assert client.created == [
        {
            "name": "quickbasket-help",
            "dimension": 768,
            "metric": "cosine",
            "spec": {"cloud": "aws", "region": "us-east-1"},
        }
    ]
    assert spec_calls == [{"cloud": "aws", "region": "us-east-1"}]
    assert result == {"pages": 1, "chunks": 1}


def test_K3_build_index_uses_same_embeddings_for_saved_pages(
    monkeypatch: Any,
    tmp_path: Path,
) -> None:
    from copilot import knowledge

    _fake_pinecone_vector_store(monkeypatch)
    page = tmp_path / "01-help.md"
    page.write_text("# Help\n\n## Delivery\nFast delivery.", encoding="utf-8")
    embeddings = object()
    client = FakePineconeClient(names=["quickbasket-help"])

    knowledge.build_index(
        client,
        embeddings,
        index_name="quickbasket-help",
        namespace="help-pages",
        folder=tmp_path,
    )

    store = FakePineconeVectorStore.instances[-1]
    assert store.kwargs["embedding"] is embeddings
    assert store.kwargs["namespace"] == "help-pages"


def test_K5a_build_index_clears_namespace_and_writes_each_chunk(
    monkeypatch: Any,
    tmp_path: Path,
) -> None:
    from copilot import knowledge

    _fake_pinecone_vector_store(monkeypatch)
    page = tmp_path / "01-help.md"
    page.write_text("# Help\n\n## Delivery\nFast delivery.", encoding="utf-8")
    client = FakePineconeClient(names=["quickbasket-help"])

    result = knowledge.build_index(
        client,
        object(),
        index_name="quickbasket-help",
        namespace="help-pages",
        folder=tmp_path,
    )

    assert client.index.delete_calls == [{"delete_all": True, "namespace": "help-pages"}]
    assert len(client.index.documents) == result["chunks"] == 1


def test_K5b_rebuilding_same_help_pages_does_not_duplicate_vectors(
    monkeypatch: Any,
    tmp_path: Path,
) -> None:
    from copilot import knowledge

    _fake_pinecone_vector_store(monkeypatch)
    page = tmp_path / "01-help.md"
    page.write_text("# Help\n\n## Delivery\nFast delivery.", encoding="utf-8")
    client = FakePineconeClient(names=["quickbasket-help"])

    first = knowledge.build_index(
        client,
        object(),
        index_name="quickbasket-help",
        namespace="help-pages",
        folder=tmp_path,
    )
    second = knowledge.build_index(
        client,
        object(),
        index_name="quickbasket-help",
        namespace="help-pages",
        folder=tmp_path,
    )

    assert first == second == {"pages": 1, "chunks": 1}
    assert len(client.index.documents) == 1


def test_K6_search_returns_three_best_results_in_score_order(monkeypatch: Any) -> None:
    from copilot import knowledge

    _fake_pinecone_vector_store(monkeypatch)
    search = knowledge.HelpSearch(
        FakePineconeClient(),
        object(),
        index_name="quickbasket-help",
        namespace="help-pages",
        min_score=0.6,
    )
    store = FakePineconeVectorStore.instances[-1]
    store.results = [
        (Document(page_content=f"result {score}", metadata={"source": f"S{score}", "file": "x.md"}), score)
        for score in (0.7, 0.95, 0.8, 0.65)
    ]

    response = search.search("delivery")

    assert response["found"] is True
    assert len(response["results"]) == 3
    assert [result["score"] for result in response["results"]] == [0.95, 0.8, 0.7]
    assert response["results"][0]["source"] == "S0.95"


def test_K7_search_below_minimum_score_returns_not_found(monkeypatch: Any) -> None:
    from copilot import knowledge

    _fake_pinecone_vector_store(monkeypatch)
    search = knowledge.HelpSearch(
        FakePineconeClient(), object(), index_name="quickbasket-help", min_score=0.6
    )
    FakePineconeVectorStore.instances[-1].results = [
        (Document(page_content="weak result", metadata={"source": "Help", "file": "x.md"}), 0.4)
    ]

    response = search.search("unknown")

    assert response == {"found": False, "results": [], "error": None}


def test_K8_search_failure_returns_clear_error_without_raising(monkeypatch: Any) -> None:
    from copilot import knowledge

    _fake_pinecone_vector_store(monkeypatch)
    search = knowledge.HelpSearch(
        FakePineconeClient(), object(), index_name="quickbasket-help", min_score=0.6
    )
    FakePineconeVectorStore.instances[-1].error = RuntimeError("pinecone unavailable")

    response = search.search("delivery")

    assert response["found"] is False
    assert response["results"] == []
    assert response["error"] == "Pinecone help search failed."
