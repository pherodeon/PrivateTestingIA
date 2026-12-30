"""Conexion a PostgreSQL + pgvector y tabla de articulos."""
from contextlib import contextmanager

import psycopg2
from pgvector.psycopg2 import register_vector

import config

SCHEMA = f"""
CREATE TABLE IF NOT EXISTS articles (
    id           UUID PRIMARY KEY,
    source_url   TEXT,
    title        TEXT,
    raw_text     TEXT,
    published_at TIMESTAMPTZ,
    embedding    vector({config.EMBEDDING_DIM})
);
ALTER TABLE articles ADD COLUMN IF NOT EXISTS source TEXT;
ALTER TABLE articles ADD COLUMN IF NOT EXISTS lang TEXT;
ALTER TABLE articles ADD COLUMN IF NOT EXISTS downloaded_at TIMESTAMPTZ;
ALTER TABLE articles ADD COLUMN IF NOT EXISTS modified_at TIMESTAMPTZ;
CREATE TABLE IF NOT EXISTS ingested_files (name TEXT PRIMARY KEY);
CREATE INDEX IF NOT EXISTS articles_published_idx ON articles (published_at);
CREATE INDEX IF NOT EXISTS articles_embedding_idx
    ON articles USING hnsw (embedding vector_cosine_ops);
"""


@contextmanager
def connect():
    server = None
    url = config.DATABASE_URL
    if not url:
        import logging

        import pixeltable_pgserver

        logging.getLogger("pixeltable_pgserver").setLevel(logging.WARNING)

        config.PG_DATA_DIR.mkdir(parents=True, exist_ok=True)
        server = pixeltable_pgserver.get_server(config.PG_DATA_DIR)
        url = server.get_uri()
    conn = None
    try:
        conn = psycopg2.connect(url)
        conn.set_client_encoding("UTF8")
        with conn, conn.cursor() as cur:
            cur.execute("CREATE EXTENSION IF NOT EXISTS vector")
            cur.execute(SCHEMA)
        register_vector(conn)
        yield conn
    finally:
        if conn:
            conn.close()
        if server:
            server.cleanup()
