
from pathlib import Path
import hashlib


PROJECT_ROOT = Path(__file__).resolve().parent.parent
KNOWLEDGE_BASE_DIR = PROJECT_ROOT / "knowledge_base"


def load_markdown_documents(directory=KNOWLEDGE_BASE_DIR):
    """
    Load all Markdown documents from the knowledge base.
    """

    directory = Path(directory)

    if not directory.exists():
        raise FileNotFoundError(
            f"Knowledge base directory not found: {directory}"
        )

    documents = []

    for file_path in sorted(directory.rglob("*.md")):

        content = file_path.read_text(encoding="utf-8")

        if not content.strip():
            continue

        documents.append({
            "source": file_path.name,
            "content": content
        })

    if not documents:
        raise ValueError("No Markdown documents found.")

    return documents


def split_long_paragraph(paragraph, max_words=250, overlap=40):
    """
    Split long paragraphs into word-based chunks with overlap.
    """

    words = paragraph.split()

    if len(words) <= max_words:
        return [paragraph]

    chunks = []
    start = 0

    while start < len(words):

        end = min(start + max_words, len(words))

        chunks.append(" ".join(words[start:end]))

        if end == len(words):
            break

        start = end - overlap

    return chunks


def chunk_document(document, max_words=250, overlap=40):
    """
    Split a Markdown document into section-aware chunks.
    """

    source = document["source"]
    content = document["content"]

    sections = []
    current_section = "Introduction"
    current_content = []

    for line in content.splitlines():

        stripped = line.strip()

        if stripped.startswith("#"):

            if current_content:
                sections.append({
                    "section": current_section,
                    "content": "\n".join(current_content)
                })

            current_section = stripped.lstrip("#").strip()
            current_content = []

        else:
            current_content.append(line)

    if current_content:
        sections.append({
            "section": current_section,
            "content": "\n".join(current_content)
        })

    chunks = []
    chunk_index = 0

    for section_data in sections:

        paragraphs = [
            paragraph.strip()
            for paragraph in section_data["content"].split("\n\n")
            if paragraph.strip()
        ]

        section_chunks = []

        for paragraph in paragraphs:
            section_chunks.extend(
                split_long_paragraph(
                    paragraph,
                    max_words=max_words,
                    overlap=overlap
                )
            )

        current_words = []

        for paragraph in section_chunks:

            paragraph_words = paragraph.split()

            if (
                current_words
                and len(current_words) + len(paragraph_words) > max_words
            ):
                chunk_text = " ".join(current_words)

                chunk_id = hashlib.sha256(
                    f"{source}|{chunk_index}|{chunk_text}".encode()
                ).hexdigest()[:16]

                chunks.append({
                    "chunk_id": chunk_id,
                    "source": source,
                    "section": section_data["section"],
                    "text": chunk_text
                })

                chunk_index += 1
                current_words = []

            current_words.extend(paragraph_words)

        if current_words:

            chunk_text = " ".join(current_words)

            chunk_id = hashlib.sha256(
                f"{source}|{chunk_index}|{chunk_text}".encode()
            ).hexdigest()[:16]

            chunks.append({
                "chunk_id": chunk_id,
                "source": source,
                "section": section_data["section"],
                "text": chunk_text
            })

            chunk_index += 1

    return chunks


def ingest_knowledge_base():
    """
    Load and chunk all knowledge base documents.
    """

    documents = load_markdown_documents()

    all_chunks = []

    for document in documents:
        chunks = chunk_document(document)
        all_chunks.extend(chunks)

    return all_chunks


if __name__ == "__main__":

    chunks = ingest_knowledge_base()

    print(f"Documents processed: {len(set(c['source'] for c in chunks))}")
    print(f"Total chunks generated: {len(chunks)}")

    for chunk in chunks[:5]:

        print("\n" + "=" * 60)
        print(f"Chunk ID: {chunk['chunk_id']}")
        print(f"Source: {chunk['source']}")
        print(f"Section: {chunk['section']}")
        print(f"Words: {len(chunk['text'].split())}")
        print(f"Content: {chunk['text'][:250]}")
