
import numpy as np
import pytest

from unittest.mock import patch, MagicMock

from src.embedding_generator import (
    load_embedding_model,
    generate_embeddings,
    EMBEDDING_DIMENSION,
    MODEL_NAME,
)


@pytest.fixture
def valid_chunks():
    return [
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


@pytest.fixture
def mock_model():
    model = MagicMock()
    model.encode.return_value = np.ones(
        (2, EMBEDDING_DIMENSION),
        dtype=np.float64
    )
    return model


# --------------------------------------------------
# Model loading
# --------------------------------------------------

def test_load_embedding_model_success():

    mock_model = MagicMock()
    mock_model.get_embedding_dimension.return_value = 768

    with patch(
        "src.embedding_generator.SentenceTransformer",
        return_value=mock_model
    ) as mock_transformer:

        model = load_embedding_model()

    mock_transformer.assert_called_once_with(MODEL_NAME)
    assert model is mock_model


def test_load_embedding_model_custom_name():

    mock_model = MagicMock()
    mock_model.get_embedding_dimension.return_value = 768

    with patch(
        "src.embedding_generator.SentenceTransformer",
        return_value=mock_model
    ) as mock_transformer:

        load_embedding_model("custom-model")

    mock_transformer.assert_called_once_with("custom-model")


def test_load_embedding_model_invalid_dimension():

    mock_model = MagicMock()
    mock_model.get_embedding_dimension.return_value = 384

    with patch(
        "src.embedding_generator.SentenceTransformer",
        return_value=mock_model
    ):

        with pytest.raises(ValueError, match="Expected 768 dimensions"):
            load_embedding_model()


def test_load_embedding_model_loading_failure():

    with patch(
        "src.embedding_generator.SentenceTransformer",
        side_effect=RuntimeError("Model loading failed")
    ):

        with pytest.raises(
            RuntimeError,
            match="Model loading failed"
        ):
            load_embedding_model()


def test_load_embedding_model_dimension_check_failure():

    mock_model = MagicMock()
    mock_model.get_embedding_dimension.side_effect = RuntimeError(
        "Dimension check failed"
    )

    with patch(
        "src.embedding_generator.SentenceTransformer",
        return_value=mock_model
    ):

        with pytest.raises(
            RuntimeError,
            match="Dimension check failed"
        ):
            load_embedding_model()


# --------------------------------------------------
# Successful embedding generation
# --------------------------------------------------

def test_generate_embeddings_success(valid_chunks, mock_model):

    embedded_chunks = generate_embeddings(valid_chunks, mock_model)

    assert len(embedded_chunks) == 2

    assert "embedding" in embedded_chunks[0]
    assert embedded_chunks[0]["chunk_id"] == "chunk_001"

    assert embedded_chunks[0]["embedding"].shape == (768,)
    assert embedded_chunks[0]["embedding"].dtype == np.float32

    mock_model.encode.assert_called_once_with(
        [
            "PK timepoint must be non-negative.",
            "Required metadata must be populated."
        ],
        batch_size=16,
        show_progress_bar=True,
        normalize_embeddings=True
    )


def test_generate_embeddings_preserves_chunk_metadata(
    valid_chunks,
    mock_model
):

    embedded_chunks = generate_embeddings(valid_chunks, mock_model)

    for original, embedded in zip(valid_chunks, embedded_chunks):
        assert embedded["chunk_id"] == original["chunk_id"]
        assert embedded["source"] == original["source"]
        assert embedded["section"] == original["section"]
        assert embedded["text"] == original["text"]


def test_generate_embeddings_converts_to_float32(
    valid_chunks,
    mock_model
):

    mock_model.encode.return_value = np.ones(
        (2, EMBEDDING_DIMENSION),
        dtype=np.float64
    )

    embedded_chunks = generate_embeddings(valid_chunks, mock_model)

    for chunk in embedded_chunks:
        assert chunk["embedding"].dtype == np.float32


def test_generate_embeddings_preserves_input_chunks(
    valid_chunks,
    mock_model
):

    original_chunks = [chunk.copy() for chunk in valid_chunks]

    generate_embeddings(valid_chunks, mock_model)

    assert valid_chunks == original_chunks


# --------------------------------------------------
# Input validation
# --------------------------------------------------

@pytest.mark.parametrize(
    "chunks",
    [
        [],
        None,
    ]
)
def test_generate_embeddings_empty_chunks(chunks, mock_model):

    with pytest.raises(ValueError, match="No document chunks"):
        generate_embeddings(chunks, mock_model)

    mock_model.encode.assert_not_called()


def test_generate_embeddings_missing_text_key(mock_model):

    chunks = [
        {
            "chunk_id": "chunk_001",
            "source": "qc_rules.md"
        }
    ]

    with pytest.raises(KeyError, match="text"):
        generate_embeddings(chunks, mock_model)

    mock_model.encode.assert_not_called()


# --------------------------------------------------
# Embedding output validation
# --------------------------------------------------

@pytest.mark.parametrize(
    "shape",
    [
        (1, 384),
        (2, 384),
        (1, 768),
        (2, 768, 1),
    ]
)
def test_generate_embeddings_invalid_shape(
    valid_chunks,
    mock_model,
    shape
):

    mock_model.encode.return_value = np.ones(
        shape,
        dtype=np.float32
    )

    with pytest.raises(
        ValueError,
        match="Unexpected embedding shape"
    ):
        generate_embeddings(valid_chunks, mock_model)


def test_generate_embeddings_encode_failure(
    valid_chunks,
    mock_model
):

    mock_model.encode.side_effect = RuntimeError(
        "Embedding generation failed"
    )

    with pytest.raises(
        RuntimeError,
        match="Embedding generation failed"
    ):
        generate_embeddings(valid_chunks, mock_model)


def test_generate_embeddings_returns_one_embedding_per_chunk(
    valid_chunks,
    mock_model
):

    embedded_chunks = generate_embeddings(valid_chunks, mock_model)

    assert len(embedded_chunks) == len(valid_chunks)

    for chunk in embedded_chunks:
        assert chunk["embedding"].shape == (EMBEDDING_DIMENSION,)
