CREATE TABLE IF NOT EXISTS qa_embeddings (
    case_id text NOT NULL,
    revision integer NOT NULL,
    content_hash text NOT NULL,
    model text NOT NULL,
    dimensions integer NOT NULL,
    embedding vector NOT NULL CHECK (vector_dims(embedding) = dimensions),
    PRIMARY KEY (case_id, model, dimensions)
);
-- Upgrade the original untyped vector column without truncating existing vectors.
ALTER TABLE qa_embeddings ALTER COLUMN embedding TYPE vector(1024);
