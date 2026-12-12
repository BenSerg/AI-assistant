CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS knowledge_chunks (
    id uuid PRIMARY KEY,
    document_id text NOT NULL,
    chunk_index integer NOT NULL,
    content text NOT NULL,
    embedding vector NOT NULL,
    metadata jsonb NOT NULL,
    UNIQUE (document_id, chunk_index)
);
