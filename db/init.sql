-- Runs once when the Postgres data directory is first created.
-- Enables pgvector so the semantic note-search column can be created.
CREATE EXTENSION IF NOT EXISTS vector;
