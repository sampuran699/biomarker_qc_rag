
import numpy as np
import pytest

from unittest.mock import patch, MagicMock

from src.embedding_generator import (
    load_embedding_model,
    generate_embeddings,
    EMBEDDING_DIMENSION,
)


def test_load_embedding_model_success():
    """A model with 768 dimensions should load successfully."""

    mock_model = MagicMock()
    mock_model.get_embedding_dimension.return_value = 768

    with patch(
        "src.embedding_generator.SentenceTransformer",
        return_value=mock_model
    ) as mock_transformer:

        model = load_embedding_model()

    mock_transformer.assert_called_once()
    assert model is mock_model


def test_load_embedding_model_invalid_dimension():
    """A model with an unexpected dimension should raise an error."""

    mock_model = MagicMock()
    mock_model.get_embedding_dimension.return_value = 384

    with patch(
        "src.embedding_generator.SentenceTransformer",
        return_value=mock_model
    ):

        with pytest.raises(ValueError, match="Expected 768 dimensions"):
            load_embedding_model()


def test_generate_embeddings_success():
    """Embeddings should be generated and added to each chunk."""

    chunks = [
        {
            "chunk_id": "chunk_001",
            "source": "qc_rules.md",
            "section": "Invalid PK Values",
            "text": "PK timepoint must be non-negative."
        },
        {
            "chunk_id": "chunk_002",
            "source": "qc_rules.md",
            "section": "Missing Metadata",
            "text": "Required metadata must be populated."
        }
    ]

    mock_model = MagicMock()

    mock_model.encode.return_value = np.ones(
        (2, EMBEDDING_DIMENSION),
        dtype=np.float64
    )

    embedded_chunks = generate_embeddings(chunks, mock_model)

    assert len(embedded_chunks) == 2

    assert "embedding" in embedded_chunks[0]
    assert embedded_chunks[0]["chunk_id"] == "chunk_001"

    assert embedded_chunks[0]["embedding"].shape == (768,)
    assert embedded_chunks[0]["embedding"].dtype == np.float32

    mock_model.encode.assert_called_once()


def test_generate_embeddings_empty_chunks():
    """Empty input should raise a ValueError."""

    mock_model = MagicMock()

    with pytest.raises(ValueError, match="No document chunks"):
        generate_embeddings([], mock_model)

    mock_model.encode.assert_not_called()


def test_generate_embeddings_invalid_shape():
    """Unexpected embedding dimensions should raise a ValueError."""

    chunks = [
        {
            "chunk_id": "chunk_001",
            "source": "qc_rules.md",
            "section": "Invalid PK Values",
            "text": "PK timepoint must be non-negative."
        }
    ]

    mock_model = MagicMock()

    mock_model.encode.return_value = np.ones(
        (1, 384),
        dtype=np.float32
    )

    with pytest.raises(ValueError, match="Unexpected embedding shape"):
        generate_embeddings(chunks, mock_model)


def test_generate_embeddings_preserves_chunk_metadata():
    """Original chunk metadata should remain available."""

    chunks = [
        {
            "chunk_id": "chunk_001",
            "source": "qc_rules.md",
            "section": "Invalid PK Values",
            "text": "Invalid PK values must be flagged."
        }
    ]

    mock_model = MagicMock()

    mock_model.encode.return_value = np.ones(
        (1, EMBEDDING_DIMENSION),
        dtype=np.float32
    )

    embedded_chunks = generate_embeddings(chunks, mock_model)

    assert embedded_chunks[0]["source"] == "qc_rules.md"
    assert embedded_chunks[0]["section"] == "Invalid PK Values"
    assert embedded_chunks[0]["text"] == chunks[0]["text"]
