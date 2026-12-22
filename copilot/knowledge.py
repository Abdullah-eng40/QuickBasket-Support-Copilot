from __future__ import annotations

import re
import hashlib
import os
from pathlib import Path
from typing import Any

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_pinecone import PineconeVectorStore
from pinecone import ServerlessSpec

from copilot.config import get_vector_client


def load_help_pages(folder: str | Path = "data/help") -> list[Document]:
    """Load Markdown help pages with the filename and first H1 as metadata."""
    pages: list[Document] = []
    for path in sorted(Path(folder).glob("*.md")):
        text = path.read_text(encoding="utf-8")
        title_match = re.search(r"(?m)^#\s+(.+?)\s*$", text)
        title = title_match.group(1).strip() if title_match else path.stem
        pages.append(
            Document(
                page_content=text,
                metadata={"file": path.name, "title": title},
            )
        )
    return pages


def _split_sections(page: Document) -> list[tuple[str, str]]:
    """Return section heading/body pairs, including unheaded page content."""
    matches = list(re.finditer(r"(?m)^##\s+(.+?)\s*$", page.page_content))
    if not matches:
        title = str(page.metadata.get("title", "Help"))
        return [(title, page.page_content.strip())]

    sections: list[tuple[str, str]] = []
    preface = page.page_content[: matches[0].start()].strip()
    preface = re.sub(r"(?m)^#\s+.+$", "", preface).strip()
    if preface:
        sections.append((str(page.metadata.get("title", "Help")), preface))

    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(page.page_content)
        body = page.page_content[match.end() : end].strip()
        if body:
            sections.append((match.group(1).strip(), body))
    return sections


def split_pages(pages: list[Document], max_chars: int = 800) -> list[Document]:
    """Split pages by H2 sections, then into overlapping character-limited chunks."""
    if max_chars < 1:
        raise ValueError("max_chars must be greater than zero.")

    overlap = min(80, max_chars // 5)
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=max_chars,
        chunk_overlap=overlap,
        separators=["\n\n", "\n", " ", ""],
        length_function=len,
    )
    chunks: list[Document] = []
    for page in pages:
        title = str(page.metadata.get("title", "Help"))
        file_name = str(page.metadata.get("file", ""))
        for heading, section_text in _split_sections(page):
            for text in splitter.split_text(section_text):
                chunks.append(
                    Document(
                        page_content=text,
                        metadata={
                            "file": file_name,
                            "title": title,
                            "heading": heading,
                            "source": f"{title} › {heading}",
                        },
                    )
                )
    return chunks


def _chunk_id(document: Document, ordinal: int) -> str:
    content = f"{document.metadata.get('file', '')}:{ordinal}:{document.page_content}"
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def build_index(
    client: Any,
    embeddings: Any,
    index_name: str | None = None,
    namespace: str | None = None,
    folder: str | Path = "data/help",
) -> dict[str, int]:
    """Create the Pinecone index if needed, clear its namespace, and index help chunks."""
    selected_index = index_name or os.getenv("PINECONE_INDEX_NAME", "quickbasket-help")
    selected_namespace = namespace or os.getenv("PINECONE_NAMESPACE", "quickbasket-help")
    names = client.list_indexes().names()
    if selected_index not in names:
        dimension = len(embeddings.embed_query("QuickBasket help center dimension check"))
        client.create_index(
            name=selected_index,
            dimension=dimension,
            metric="cosine",
            spec=ServerlessSpec(
                cloud=os.getenv("PINECONE_CLOUD", "aws"),
                region=os.getenv("PINECONE_REGION", "us-east-1"),
            ),
        )

    index = client.Index(selected_index)
    index.delete(delete_all=True, namespace=selected_namespace)
    pages = load_help_pages(folder)
    chunks = split_pages(pages)
    vector_store = PineconeVectorStore(
        index=index,
        embedding=embeddings,
        namespace=selected_namespace,
    )
    ids = [_chunk_id(chunk, ordinal) for ordinal, chunk in enumerate(chunks)]
    if chunks:
        vector_store.add_documents(chunks, ids=ids)
    return {"pages": len(pages), "chunks": len(chunks)}


class HelpSearch:
    """Search Pinecone help chunks and apply the configured minimum relevance score."""

    def __init__(
        self,
        client: Any | None = None,
        embeddings: Any | None = None,
        index_name: str | None = None,
        namespace: str | None = None,
        min_score: float = 0.6,
    ) -> None:
        self.client = client if client is not None else get_vector_client()
        self.index_name = index_name or os.getenv("PINECONE_INDEX_NAME", "quickbasket-help")
        self.namespace = namespace or os.getenv("PINECONE_NAMESPACE", "quickbasket-help")
        self.min_score = min_score
        self.vector_store = PineconeVectorStore(
            index=self.client.Index(self.index_name),
            embedding=embeddings,
            namespace=self.namespace,
        )

    def search(self, query: str) -> dict[str, Any]:
        try:
            scored = self.vector_store.similarity_search_with_score(query, k=3)
            scored.sort(key=lambda item: item[1], reverse=True)
            if not scored or scored[0][1] < self.min_score:
                return {"found": False, "results": [], "error": None}
            results = [
                {
                    "text": document.page_content,
                    "source": document.metadata.get("source", "Help center"),
                    "file": document.metadata.get("file", ""),
                    "score": float(score),
                }
                for document, score in scored[:3]
            ]
            return {"found": True, "results": results, "error": None}
        except Exception:
            return {"found": False, "results": [], "error": "Pinecone help search failed."}
