
import numpy as np
import pytest

from unittest.mock import MagicMock, patch

from src.retriever import retrieve_relevant_chunks


@pytest.fixture
def mock_model():
    model = MagicMock()
    model.encode.return_value = np.ones(768, dtype=np.float32)
    return model


@pytest.fixture
def mock_database():
    mock_engine = MagicMock()

    connection = mock_engine.connect.return_value.__enter__.return_value

    connection.execute.return_value.mappings.return_value.all.return_value = [
        {
            "chunk_id": "chunk_001",
            "source": "qc_rules.md",
            "section": "Invalid PK Values",
            "content": "PK timepoint must be non-negative.",
            "similarity": 0.92
        },
        {
            "chunk_id": "chunk_002",
            "source": "qc_rules.md",
            "section": "Missing Metadata",
            "content": "Required metadata must be populated.",
            "similarity": 0.81
        }
    ]

    return mock_engine


def test_retrieve_relevant_chunks_success(mock_model, mock_database):
    """Relevant chunks should be returned from the database."""

    with patch("src.retriever.engine", mock_database):
        results = retrieve_relevant_chunks(
            question="What makes a PK value invalid?",
            model=mock_model,
            top_k=2
        )

    assert len(results) == 2
    assert results[0]["section"] == "Invalid PK Values"
    assert results[0]["similarity"] == 0.92

    mock_model.encode.assert_called_once_with(
        "What makes a PK value invalid?",
        normalize_embeddings=True
    )


def test_retrieve_uses_requested_top_k(mock_model, mock_database):
    """The requested result limit should be passed to SQL."""

    with patch("src.retriever.engine", mock_database):
        retrieve_relevant_chunks(
            question="Explain invalid PK values.",
            model=mock_model,
            top_k=5
        )

    connection = mock_database.connect.return_value.__enter__.return_value

    params = connection.execute.call_args.args[1]

    assert params["top_k"] == 5


def test_retrieve_passes_embedding_to_database(mock_model, mock_database):
    """The encoded question vector should be passed to PostgreSQL."""

    with patch("src.retriever.engine", mock_database):
        retrieve_relevant_chunks(
            question="Explain invalid PK values.",
            model=mock_model
        )

    connection = mock_database.connect.return_value.__enter__.return_value

    params = connection.execute.call_args.args[1]

    assert params["embedding"] == [1.0] * 768


def test_retrieve_empty_question_raises_error(mock_model, mock_database):
    """Empty questions should be rejected."""

    with patch("src.retriever.engine", mock_database):
        with pytest.raises(ValueError, match="Question cannot be empty"):
            retrieve_relevant_chunks("", mock_model)

    mock_model.encode.assert_not_called()


def test_retrieve_whitespace_question_raises_error(mock_model, mock_database):
    """Whitespace-only questions should be rejected."""

    with patch("src.retriever.engine", mock_database):
        with pytest.raises(ValueError, match="Question cannot be empty"):
            retrieve_relevant_chunks("   ", mock_model)

    mock_model.encode.assert_not_called()


def test_retrieve_invalid_top_k_raises_error(mock_model, mock_database):
    """A result limit below one should be rejected."""

    with patch("src.retriever.engine", mock_database):
        with pytest.raises(ValueError, match="top_k must be at least 1"):
            retrieve_relevant_chunks(
                "Explain invalid PK values.",
                mock_model,
                top_k=0
            )

    mock_model.encode.assert_not_called()


def test_retrieve_empty_database_results(mock_model):
    """An empty database result should return an empty list."""

    mock_engine = MagicMock()

    connection = mock_engine.connect.return_value.__enter__.return_value

    connection.execute.return_value.mappings.return_value.all.return_value = []

    with patch("src.retriever.engine", mock_engine):
        results = retrieve_relevant_chunks(
            question="A question with no matching chunks.",
            model=mock_model
        )

    assert results == []
