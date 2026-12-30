"""ETL: JSONL de RAW_DIR -> PostgreSQL -> embeddings."""
import json
import logging

from psycopg2.extras import execute_values

import config
import db
import embeddings

log = logging.getLogger("ingest")
COLUMNS = ("id", "source_url", "title", "raw_text", "published_at",
           "source", "lang", "downloaded_at", "modified_at")


def load_raw(conn):
    inserted = 0
    with conn, conn.cursor() as cur:
        cur.execute("SELECT name FROM ingested_files")
        done = {name for (name,) in cur.fetchall()}
    for path in sorted(config.RAW_DIR.glob("*.jsonl")):
        if path.name in done:
            continue
        rows = []
        with open(path, encoding="utf-8") as f:
            for n, line in enumerate(f, 1):
                try:
                    r = json.loads(line)
                    rows.append(tuple(
                        (r.get(k) or "").replace("\x00", "") or None
                        for k in COLUMNS))
                except (json.JSONDecodeError, AttributeError):
                    log.warning("Linea %d invalida en %s", n, path.name)
        with conn, conn.cursor() as cur:
            if rows:
                new = execute_values(cur, f"INSERT INTO articles ({', '.join(COLUMNS)}) VALUES %s"
                                     " ON CONFLICT (id) DO UPDATE SET source = EXCLUDED.source,"
                                     " lang = EXCLUDED.lang, downloaded_at = EXCLUDED.downloaded_at"
                                     " WHERE articles.downloaded_at IS NULL"
                                     " RETURNING (xmax = 0)", rows, fetch=True)
                inserted += sum(is_new for (is_new,) in new)
            cur.execute("INSERT INTO ingested_files VALUES (%s) ON CONFLICT DO NOTHING", (path.name,))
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
