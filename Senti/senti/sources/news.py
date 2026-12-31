"""Adaptador de SOLO LECTURA sobre la base PostgreSQL de DailyPlanet."""
import hashlib
import os
import re
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Protocol

import numpy as np
import psycopg2
from pgvector.psycopg2 import register_vector

from senti import clock
from senti.domain import NewsDoc

LANG = {"esp": "es", "es": "es", "eng": "en", "en": "en"}


def to_array(vector):
    """pgvector devuelve Vector o ndarray segun la version."""
    return np.asarray(getattr(vector, "to_numpy", lambda: vector)(), dtype=np.float32)


class NewsSource(Protocol):
    def iter_docs(self, since: datetime) -> Iterator[NewsDoc]: ...


def domain(url):
    return re.sub(r"^https?://(www\.)?", "", url or "").split("/")[0].lower()


class DailyPlanetSource:
    def __init__(self, sources, url=None, pg_data=None):
        self.sources = set(sources)
        self.url = url or os.getenv("NEWS_DATABASE_URL")
        self.pg_data = Path(pg_data or os.getenv("PG_DATA_DIR") or r"C:\databases\postgres_data")

    @contextmanager
    def _connect(self):
        server, url = None, self.url
        if not url:
            import pixeltable_pgserver

            server = pixeltable_pgserver.get_server(self.pg_data)
            url = server.get_uri()
        conn = None
        try:
            conn = psycopg2.connect(url)
            conn.set_client_encoding("UTF8")
            register_vector(conn)
            conn.rollback()
            conn.set_session(readonly=True)
            yield conn
        finally:
            if conn:
                conn.close()
            if server:
                server.cleanup()

    def iter_with_vectors(self, since):
        pattern = "://(www[.])?(" + "|".join(map(re.escape, sorted(self.sources))) + ")/"
        with self._connect() as conn, conn.cursor("senti") as cur:
            cur.execute("SELECT id, source_url, lang, title, left(raw_text, 6000), published_at, "
                        "downloaded_at, embedding FROM articles "
                        "WHERE source_url ~* %s AND published_at >= %s ORDER BY published_at",
                        (pattern, since))
            for doc_id, url, lang, title, body, published, seen, vector in cur:
                if domain(url) not in self.sources or seen is None:
                    continue
                source = domain(url)
                # los RSS en directo no guardan idioma: estos medios publican en espanol salvo aviso
                doc = NewsDoc(doc_id=str(doc_id), source=source, url=url, title=title or "", body=body,
                              lang=LANG.get(lang, "es"), published_at=published,
                              published_precision=clock.precision(published), first_seen_at=seen,
                              content_hash=hashlib.sha256((body or "").encode()).hexdigest())
                yield doc, (to_array(vector) if vector is not None else None)

    def iter_docs(self, since):
        for doc, _ in self.iter_with_vectors(since):
            yield doc
