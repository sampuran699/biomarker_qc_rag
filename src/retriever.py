
from sqlalchemy import text

from src.database import engine
from src.embedding_generator import load_embedding_model


def retrieve_relevant_chunks(
    question,
    model,
    top_k=3
):
    """
    Retrieve relevant knowledge-base chunks using cosine similarity.
    """

    if not question or not question.strip():
        raise ValueError("Question cannot be empty.")

    if top_k < 1:
        raise ValueError("top_k must be at least 1.")

    question_embedding = model.encode(
        question,
        normalize_embeddings=True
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



if __name__ == "__main__":

    print("Loading embedding model...")

    model = load_embedding_model()

    test_questions = [
        "Why are repeated PK records flagged as warnings?",
        "What happens when a sample references a subject that does not exist?",
        "What are the valid screening and confirmatory values?",
        "When should a missing assay result cause pipeline failure?",
        "What is the difference between an error and a warning?",
        "What conditions make a PK concentration invalid?"
    ]

    for question in test_questions:

        print("\n" + "=" * 80)
        print(f"QUESTION: {question}")

        results = retrieve_relevant_chunks(
            question=question,
            model=model,
            top_k=3
        )

        for rank, result in enumerate(results, start=1):

            print(
                f"\nRank {rank}: {result['section']}"
                f" | Similarity: {result['similarity']:.4f}"
            )

            print(result["content"][:250])
