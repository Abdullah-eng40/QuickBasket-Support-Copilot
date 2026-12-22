from __future__ import annotations

from pathlib import Path

from langchain_core.documents import Document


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
