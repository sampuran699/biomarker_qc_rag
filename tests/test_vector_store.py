
from unittest.mock import MagicMock, patch

import numpy as np
import pytest

from src.vector_store import store_embeddings


# --------------------------------------------------
# Fixtures
# --------------------------------------------------

@pytest.fixture
def embedded_chunks():
    return [
        {
            "chunk_id": "chunk_001",
            "source": "qc_rules.md",
            "section": "ADA QC",
            "text": "Check ADA result consistency.",
            "embedding": np.array([0.1, 0.2, 0.3]),
        },
        {
            "chunk_id": "chunk_002",
            "source": "qc_rules.md",
            "section": "PK QC",
            "text": "Check PK concentration values.",
            "embedding": np.array([0.4, 0.5, 0.6]),
        },
    ]


# --------------------------------------------------
# Successful storage tests
# --------------------------------------------------

@patch("src.vector_store.engine")
def test_store_embeddings_success(mock_engine, embedded_chunks):

    mock_connection = MagicMock()

    mock_engine.begin.return_value.__enter__.return_value = (
        mock_connection
    )

    result = store_embeddings(embedded_chunks)

    assert result == 2
    mock_engine.begin.assert_called_once()
    mock_connection.execute.assert_called_once()


@patch("src.vector_store.engine")
def test_store_embeddings_converts_records_correctly(
    mock_engine,
    embedded_chunks,
):

    mock_connection = MagicMock()

    mock_engine.begin.return_value.__enter__.return_value = (
        mock_connection
    )

    store_embeddings(embedded_chunks)

    records = mock_connection.execute.call_args[0][1]

    assert len(records) == 2

    assert records[0] == {
        "chunk_id": "chunk_001",
        "source": "qc_rules.md",
        "section": "ADA QC",
        "content": "Check ADA result consistency.",
        "embedding": [0.1, 0.2, 0.3],
    }

    assert records[1] == {
        "chunk_id": "chunk_002",
        "source": "qc_rules.md",
        "section": "PK QC",
        "content": "Check PK concentration values.",
        "embedding": [0.4, 0.5, 0.6],
    }


@patch("src.vector_store.engine")
def test_store_embeddings_maps_text_to_content(
    mock_engine,
    embedded_chunks,
):

    mock_connection = MagicMock()

    mock_engine.begin.return_value.__enter__.return_value = (
        mock_connection
    )

    store_embeddings(embedded_chunks)

    records = mock_connection.execute.call_args[0][1]

    assert "text" not in records[0]
    assert "content" in records[0]
    assert records[0]["content"] == embedded_chunks[0]["text"]


@patch("src.vector_store.engine")
def test_store_embeddings_converts_numpy_arrays_to_lists(
    mock_engine,
    embedded_chunks,
):

    mock_connection = MagicMock()

    mock_engine.begin.return_value.__enter__.return_value = (
        mock_connection
    )

    store_embeddings(embedded_chunks)

    records = mock_connection.execute.call_args[0][1]

    for record in records:
        assert isinstance(record["embedding"], list)


# --------------------------------------------------
# Empty input test
# --------------------------------------------------

def test_store_embeddings_with_empty_input():

    with patch("src.vector_store.engine") as mock_engine:
        result = store_embeddings([])

    assert result == 0
    mock_engine.begin.assert_not_called()


# --------------------------------------------------
# Database error test
# --------------------------------------------------

@patch("src.vector_store.engine")
def test_store_embeddings_propagates_database_errors(
    mock_engine,
    embedded_chunks,
):

    mock_connection = MagicMock()

    mock_connection.execute.side_effect = RuntimeError(
        "Database insertion failed"
    )

    mock_engine.begin.return_value.__enter__.return_value = (
        mock_connection
    )

    with pytest.raises(
        RuntimeError,
        match="Database insertion failed",
    ):
        store_embeddings(embedded_chunks)


# --------------------------------------------------
# Multiple records test
# --------------------------------------------------

@patch("src.vector_store.engine")
def test_store_embeddings_returns_correct_record_count(
    mock_engine,
):

    mock_connection = MagicMock()

    mock_engine.begin.return_value.__enter__.return_value = (
        mock_connection
    )

    chunks = [
        {
            "chunk_id": f"chunk_{i}",
            "source": "document.md",
            "section": "Section",
            "text": f"Content {i}",
            "embedding": np.array([0.1, 0.2, 0.3]),
        }
        for i in range(10)
    ]

    result = store_embeddings(chunks)

    assert result == 10

    records = mock_connection.execute.call_args[0][1]

    assert len(records) == 10
@patch("src.vector_store.engine")
def test_store_embeddings_uses_upsert_query(
    mock_engine,
    embedded_chunks,
):
    mock_connection = MagicMock()

    mock_engine.begin.return_value.__enter__.return_value = (
        mock_connection
    )

    store_embeddings(embedded_chunks)

    query = str(mock_connection.execute.call_args[0][0])

    assert "ON CONFLICT (chunk_id)" in query
    assert "DO UPDATE SET" in query
    assert "embedding = EXCLUDED.embedding" in query