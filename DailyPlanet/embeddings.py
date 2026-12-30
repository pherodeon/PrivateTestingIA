"""Embeddings locales en CPU (fastembed / ONNX)."""
from functools import lru_cache

from fastembed import TextEmbedding

import config


@lru_cache(maxsize=1)
def model():
    return TextEmbedding(config.EMBEDDING_MODEL, cache_dir=str(config.MODEL_DIR),
                         providers=["CPUExecutionProvider"])


def embed(texts):
    return list(model().embed(texts))


def generate_and_store_embeddings(conn, batch_size=64):
    """Calcula los embeddings de los articulos que aun no lo tienen."""
    total = 0
    while True:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT id, title, raw_text FROM articles WHERE embedding IS NULL LIMIT %s",
                        (batch_size,))
            rows = cur.fetchall()
            if not rows:
                return total
            vectors = embed([f"{t or ''}\n{x or ''}"[:2000] for _, t, x in rows])
            for (art_id, _, _), vec in zip(rows, vectors):
                cur.execute("UPDATE articles SET embedding = %s WHERE id = %s", (vec, art_id))
        total += len(rows)
