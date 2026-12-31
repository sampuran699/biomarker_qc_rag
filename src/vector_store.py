
from sqlalchemy import text

from src.database import engine
from src.embedding_generator import (
    ingest_knowledge_base,
    load_embedding_model,
    generate_embeddings
)


def store_embeddings(embedded_chunks):
    """
    Insert or update document chunks and embeddings in PostgreSQL.

    Returns:
        int: Number of chunks processed.
    """

    if not embedded_chunks:
        return 0

    query = text("""
        INSERT INTO document_chunks (
            chunk_id,
            source,
            section,
            content,
            embedding
        )
        VALUES (
            :chunk_id,
            :source,
            :section,
            :content,
            CAST(:embedding AS vector)
        )
        ON CONFLICT (chunk_id)
        DO UPDATE SET
            source = EXCLUDED.source,
            section = EXCLUDED.section,
            content = EXCLUDED.content,
            embedding = EXCLUDED.embedding;
    """)

    records = []

    for chunk in embedded_chunks:
        records.append({
            "chunk_id": chunk["chunk_id"],
            "source": chunk["source"],
            "section": chunk["section"],
            "content": chunk["text"],
            "embedding": chunk["embedding"].tolist()
        })

    with engine.begin() as connection:
        connection.execute(query, records)

    return len(records)


if __name__ == "__main__":

    print("Loading knowledge base...")

    chunks = ingest_knowledge_base()

    print("Loading embedding model...")

    model = load_embedding_model()

    print("Generating embeddings...")

    embedded_chunks = generate_embeddings(chunks, model)

    print("Storing embeddings in PostgreSQL...")

    count = store_embeddings(embedded_chunks)

    print(f"Successfully stored {count} document chunks.")
