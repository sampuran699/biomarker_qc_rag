
import pytest

from src.rag_ingestion import (
    load_markdown_documents,
    split_long_paragraph,
    chunk_document,
)


def test_load_markdown_documents(tmp_path):
    """Markdown files should be loaded from the directory."""

    (tmp_path / "rules.md").write_text(
        "# QC Rules\nCheck sample IDs.",
        encoding="utf-8"
    )

    documents = load_markdown_documents(tmp_path)

    assert len(documents) == 1
    assert documents[0]["source"] == "rules.md"
    assert "Check sample IDs" in documents[0]["content"]


def test_load_markdown_documents_ignores_empty_files(tmp_path):
    """Empty Markdown files should be skipped."""

    (tmp_path / "empty.md").write_text("   ", encoding="utf-8")
    (tmp_path / "valid.md").write_text(
        "# Introduction\nValid content.",
        encoding="utf-8"
    )

    documents = load_markdown_documents(tmp_path)

    assert len(documents) == 1
    assert documents[0]["source"] == "valid.md"


def test_missing_directory_raises_error(tmp_path):
    """A missing knowledge base directory should raise an error."""

    missing_dir = tmp_path / "missing"

    with pytest.raises(FileNotFoundError):
        load_markdown_documents(missing_dir)


def test_no_markdown_documents_raises_error(tmp_path):
    """An empty directory should raise a ValueError."""

    with pytest.raises(ValueError, match="No Markdown documents"):
        load_markdown_documents(tmp_path)


def test_split_short_paragraph():
    """Short paragraphs should remain unchanged."""

    paragraph = "This is a short paragraph."

    chunks = split_long_paragraph(paragraph, max_words=10)

    assert chunks == [paragraph]


def test_split_long_paragraph_respects_word_limit():
    """Long paragraphs should be split within the word limit."""

    paragraph = " ".join(f"word{i}" for i in range(600))

    chunks = split_long_paragraph(
        paragraph,
        max_words=100,
        overlap=20
    )

    assert len(chunks) > 1
    assert all(len(chunk.split()) <= 100 for chunk in chunks)


def test_split_long_paragraph_preserves_overlap():
    """Adjacent chunks should contain the configured overlap."""

    paragraph = " ".join(f"word{i}" for i in range(250))

    chunks = split_long_paragraph(
        paragraph,
        max_words=100,
        overlap=20
    )

    first_words = chunks[0].split()
    second_words = chunks[1].split()

    assert first_words[-20:] == second_words[:20]


def test_chunk_document_preserves_sections():
    """Chunks should retain their Markdown section names."""

    document = {
        "source": "qc_rules.md",
        "content": """
# Introduction

General QC information.

# Invalid PK Values

Timepoint must be non-negative.

# Missing Metadata

Metadata fields must be populated.
"""
    }

    chunks = chunk_document(document)

    sections = {chunk["section"] for chunk in chunks}

    assert "Introduction" in sections
    assert "Invalid PK Values" in sections
    assert "Missing Metadata" in sections


def test_chunk_document_respects_word_limit():
    """Generated chunks should respect the configured maximum."""

    document = {
        "source": "long.md",
        "content": "# Long Section\n\n" + " ".join(
            f"word{i}" for i in range(500)
        )
    }

    chunks = chunk_document(
        document,
        max_words=100,
        overlap=20
    )

    assert len(chunks) > 1
    assert all(len(chunk["text"].split()) <= 100 for chunk in chunks)


def test_chunk_ids_are_deterministic():
    """Identical input should produce identical chunk IDs."""

    document = {
        "source": "rules.md",
        "content": "# QC Rules\n\nCheck sample identifiers."
    }

    first_run = chunk_document(document)
    second_run = chunk_document(document)

    first_ids = [chunk["chunk_id"] for chunk in first_run]
    second_ids = [chunk["chunk_id"] for chunk in second_run]

    assert first_ids == second_ids


def test_chunk_ids_are_unique():
    """Different chunks should have different IDs."""

    document = {
        "source": "rules.md",
        "content": (
            "# First Section\n\nCheck sample identifiers.\n\n"
            "# Second Section\n\nCheck PK values."
        )
    }

    chunks = chunk_document(document)

    chunk_ids = [chunk["chunk_id"] for chunk in chunks]

    assert len(chunk_ids) == len(set(chunk_ids))
