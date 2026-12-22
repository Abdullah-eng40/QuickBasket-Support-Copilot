from __future__ import annotations

import re
from pathlib import Path

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter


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
