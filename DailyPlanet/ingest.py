"""ETL: JSONL de RAW_DIR -> PostgreSQL -> embeddings."""
import json
import logging

from psycopg2.extras import execute_values

import config
import db
import embeddings

log = logging.getLogger("ingest")


def load_raw(conn):
    inserted = 0
    for path in sorted(config.RAW_DIR.glob("*.jsonl")):
        rows = []
        with open(path, encoding="utf-8") as f:
            for n, line in enumerate(f, 1):
                try:
                    r = json.loads(line)
                    rows.append(tuple(
                        (r.get(k) or "").replace("\x00", "") or None
                        for k in ("id", "source_url", "title", "raw_text", "published_at")))
                except (json.JSONDecodeError, AttributeError):
                    log.warning("Linea %d invalida en %s", n, path.name)
        if rows:
            with conn, conn.cursor() as cur:
                new = execute_values(cur, "INSERT INTO articles (id, source_url, title, raw_text,"
                                     " published_at) VALUES %s ON CONFLICT (id) DO NOTHING RETURNING id",
                                     rows, fetch=True)
            inserted += len(new)
    return inserted


def run():
    with db.connect() as conn:
        inserted = load_raw(conn)
        embedded = embeddings.generate_and_store_embeddings(conn)
    log.info("Articulos insertados: %d, embeddings generados: %d", inserted, embedded)
    return inserted, embedded


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    run()
