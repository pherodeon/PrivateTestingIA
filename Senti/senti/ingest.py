"""Noticias nuevas -> reloj -> enlace -> grupos de repetidas. No toca las puntuaciones."""
from datetime import datetime

from senti import clock
from senti.linking.link import group_duplicates, link


def ingest_news(conn, source, targets, since, threshold=0.93, days=5):
    vectors = []
    with conn:
        conn.execute("DELETE FROM doc_target")
        for doc, vector in source.iter_with_vectors(since):
            available, quality = clock.availability(doc.published_at, doc.published_precision,
                                                    doc.first_seen_at)
            # INSERT OR IGNORE: se conserva la primera version vista
            conn.execute("INSERT OR IGNORE INTO doc VALUES (?,?,?,?,?,?,?,?,?,?,?,?,NULL)", (
                doc.doc_id, doc.source, doc.lang, doc.title, doc.body, doc.url,
                doc.published_at and doc.published_at.isoformat(), doc.published_precision,
                doc.first_seen_at.isoformat(), doc.content_hash,
                available and available.isoformat(), quality))
            vectors.append((doc.doc_id, vector))
        stored = {r[0]: r[1:] for r in conn.execute("SELECT doc_id, title, body, available_at FROM doc")}
        for doc_id, (title, body, available) in stored.items():
            if available is None:
                continue
            for target in targets:
                found = link(title, body, target)
                if found:
                    conn.execute("INSERT INTO doc_target VALUES (?,?,?,?)", (doc_id, target.id, *found))
        usable = [(d, datetime.fromisoformat(stored[d][2]), v) for d, v in vectors if stored[d][2]]
        conn.executemany("UPDATE doc SET group_id=? WHERE doc_id=?",
                         [(g, d) for d, g in group_duplicates(usable, threshold, days).items()])
    return len(vectors)
