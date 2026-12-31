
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


# --------------------------------------------------
# Successful retrieval
# --------------------------------------------------

def test_retrieve_relevant_chunks_success(mock_model, mock_database):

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

    with patch("src.retriever.engine", mock_database):
        retrieve_relevant_chunks(
            question="Explain invalid PK values.",
            model=mock_model
        )

    connection = mock_database.connect.return_value.__enter__.return_value

    params = connection.execute.call_args.args[1]

    assert params["embedding"] == [1.0] * 768


def test_retrieve_empty_database_results(mock_model):

    mock_engine = MagicMock()

    connection = mock_engine.connect.return_value.__enter__.return_value
    connection.execute.return_value.mappings.return_value.all.return_value = []

    with patch("src.retriever.engine", mock_engine):
        results = retrieve_relevant_chunks(
            question="A question with no matching chunks.",
            model=mock_model
        )

    assert results == []


def test_retrieved_rows_are_dictionaries(mock_model, mock_database):

    with patch("src.retriever.engine", mock_database):
        results = retrieve_relevant_chunks(
            "Explain PK QC",
            mock_model
        )

    assert isinstance(results, list)
    assert all(isinstance(row, dict) for row in results)


# --------------------------------------------------
# Question validation
# --------------------------------------------------

@pytest.mark.parametrize(
    "question",
    ["", "   ", None, 123, []]
)
def test_invalid_question_raises_error(
    question,
    mock_model,
    mock_database
):

    with patch("src.retriever.engine", mock_database):
        with pytest.raises(ValueError, match="non-empty string"):
            retrieve_relevant_chunks(question, mock_model)

    mock_model.encode.assert_not_called()
    mock_database.connect.assert_not_called()


# --------------------------------------------------
# top_k validation
# --------------------------------------------------

@pytest.mark.parametrize(
    "top_k",
    [0, -1, -10, 1.5, True, False, "3", None]
)
def test_invalid_top_k_raises_error(
    top_k,
    mock_model,
    mock_database
):

    with patch("src.retriever.engine", mock_database):
        with pytest.raises(ValueError, match="positive integer"):
            retrieve_relevant_chunks(
                "Explain invalid PK values.",
                mock_model,
                top_k=top_k
            )

    mock_model.encode.assert_not_called()
    mock_database.connect.assert_not_called()


# --------------------------------------------------
# Embedding generation
# --------------------------------------------------

def test_embedding_failure_propagates(mock_model, mock_database):

    mock_model.encode.side_effect = RuntimeError(
        "Embedding generation failed"
    )

    with patch("src.retriever.engine", mock_database):
        with pytest.raises(
            RuntimeError,
            match="Embedding generation failed"
        ):
            retrieve_relevant_chunks(
                "Explain PK QC",
                mock_model
            )

    mock_database.connect.assert_not_called()


def test_embedding_without_tolist_raises_error(mock_model, mock_database):

    mock_model.encode.return_value = [0.1, 0.2, 0.3]

    with patch("src.retriever.engine", mock_database):
        with pytest.raises(
            ValueError,
            match="support conversion to a list"
        ):
            retrieve_relevant_chunks(
                "Explain PK QC",
                mock_model
            )

    mock_database.connect.assert_not_called()


# --------------------------------------------------
# SQL query validation
# --------------------------------------------------

def test_database_query_contains_vector_similarity(
    mock_model,
    mock_database
):

    with patch("src.retriever.engine", mock_database):
        retrieve_relevant_chunks(
            "Explain PK QC",
            mock_model
        )

    connection = mock_database.connect.return_value.__enter__.return_value

    query = str(connection.execute.call_args.args[0])

    assert "document_chunks" in query
    assert "embedding <=>" in query
    assert "similarity" in query
    assert "LIMIT :top_k" in query
    assert "WHERE embedding IS NOT NULL" in query


# --------------------------------------------------
# Database error handling
# --------------------------------------------------

def test_database_connection_error_propagates(
    mock_model,
    mock_database
):

    mock_database.connect.side_effect = RuntimeError(
        "Database unavailable"
    )

    with patch("src.retriever.engine", mock_database):
        with pytest.raises(
            RuntimeError,
            match="Database unavailable"
        ):
            retrieve_relevant_chunks(
                "Explain PK QC",
                mock_model
            )


def test_database_execution_error_propagates(
    mock_model,
    mock_database
):

    connection = mock_database.connect.return_value.__enter__.return_value

    connection.execute.side_effect = RuntimeError(
        "Query execution failed"
    )

    with patch("src.retriever.engine", mock_database):
        with pytest.raises(
            RuntimeError,
            match="Query execution failed"
        ):
            retrieve_relevant_chunks(
                "Explain PK QC",
                mock_model
            )
