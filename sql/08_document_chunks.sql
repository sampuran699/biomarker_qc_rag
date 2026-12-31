
CREATE TABLE IF NOT EXISTS document_chunks (
    chunk_id VARCHAR(64) PRIMARY KEY,
    source VARCHAR(255) NOT NULL,
    section VARCHAR(255) NOT NULL,
    content TEXT NOT NULL,
    embedding VECTOR(768),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_document_chunks_source
ON document_chunks(source);

CREATE INDEX IF NOT EXISTS idx_document_chunks_section
ON document_chunks(section);
