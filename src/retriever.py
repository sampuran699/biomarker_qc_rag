
from sqlalchemy import text

from src.database import engine


def retrieve_relevant_chunks(
    question,
    model,
    top_k=3
):
    """
    Retrieve relevant knowledge-base chunks using cosine similarity.
    """

    if not isinstance(question, str) or not question.strip():
        raise ValueError("Question must be a non-empty string.")

    if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k < 1:
        raise ValueError("top_k must be a positive integer.")

    question_embedding = model.encode(
        question,
        normalize_embeddings=True
    )

    if not hasattr(question_embedding, "tolist"):
        raise ValueError(
            "Question embedding must support conversion to a list."
        )

    query = text("""
        SELECT
            chunk_id,
            source,
            section,
            content,
            1 - (embedding <=> CAST(:embedding AS vector))
                AS similarity
        FROM document_chunks
        WHERE embedding IS NOT NULL
        ORDER BY embedding <=> CAST(:embedding AS vector)
        LIMIT :top_k;
    """)

    with engine.connect() as connection:
        results = connection.execute(
            query,
            {
                "embedding": question_embedding.tolist(),
                "top_k": top_k
            }
        ).mappings().all()

    return [dict(row) for row in results]
