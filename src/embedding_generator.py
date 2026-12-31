
import numpy as np
from sentence_transformers import SentenceTransformer

from src.rag_ingestion import ingest_knowledge_base


MODEL_NAME = "BAAI/bge-base-en-v1.5"
EMBEDDING_DIMENSION = 768


def load_embedding_model(model_name=MODEL_NAME):
    """
    Load the sentence-transformer embedding model.
    """

    model = SentenceTransformer(model_name)

    dimension = model.get_embedding_dimension()

    if dimension != EMBEDDING_DIMENSION:
        raise ValueError(
            f"Expected {EMBEDDING_DIMENSION} dimensions, "
            f"but model returned {dimension}."
        )

    return model


def generate_embeddings(chunks, model):
    """
    Generate embeddings for document chunks.
    """

    if not chunks:
        raise ValueError("No document chunks provided.")

    texts = [chunk["text"] for chunk in chunks]

    embeddings = model.encode(
        texts,
        batch_size=16,
        show_progress_bar=True,
        normalize_embeddings=True
    )

    if embeddings.shape != (len(chunks), EMBEDDING_DIMENSION):
        raise ValueError(
            f"Unexpected embedding shape: {embeddings.shape}"
        )

    embedded_chunks = []

    for chunk, embedding in zip(chunks, embeddings):

        embedded_chunks.append({
            **chunk,
            "embedding": embedding.astype(np.float32)
        })

    return embedded_chunks


if __name__ == "__main__":

    print("Loading knowledge base...")

    chunks = ingest_knowledge_base()

    print(f"Chunks loaded: {len(chunks)}")

    print("\nLoading embedding model...")

    model = load_embedding_model()

    print("Embedding model loaded successfully.")

    print("\nGenerating embeddings...")

    embedded_chunks = generate_embeddings(chunks, model)

    print("\nEmbedding generation completed.")

    print(f"Total embeddings: {len(embedded_chunks)}")

    print(
        "Embedding dimensions:",
        embedded_chunks[0]["embedding"].shape
    )

    print(
        "First embedding sample:",
        embedded_chunks[0]["embedding"][:5]
    )

    print(
        "First embedding norm:",
        np.linalg.norm(embedded_chunks[0]["embedding"])
    )
