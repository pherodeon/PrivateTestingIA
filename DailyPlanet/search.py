"""Busqueda semantica: python search.py "precios regulados del gas" """
import sys

import db
import embeddings


def search(query, limit=5):
    vec = embeddings.embed([query])[0]
    with db.connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT title, source_url, published_at, embedding <=> %s AS distance "
                    "FROM articles WHERE embedding IS NOT NULL ORDER BY distance LIMIT %s",
                    (vec, limit))
        return cur.fetchall()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 2:
        sys.exit('Uso: python search.py "consulta"')
    for title, url, date, dist in search(" ".join(sys.argv[1:])):
        print(f"{dist:.3f}  {date:%Y-%m-%d}  {title}\n       {url}" if date
              else f"{dist:.3f}  s/f         {title}\n       {url}")
