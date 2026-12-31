"""Cola reanudable: solo puntua lo pendiente. Dos fallos dejan la fila en failed."""
import platform

from senti.domain import ScoreRequest

MAX_ATTEMPTS = 2


def requests_for(conn, scorer, targets, where="", params=()):
    by_id = {t.id: t for t in targets}
    rows = conn.execute(
        "SELECT dt.doc_id, dt.target_id, d.lang, d.title, d.body FROM doc_target dt "
        "JOIN doc d USING (doc_id) LEFT JOIN score s ON s.doc_id=dt.doc_id AND s.target_id=dt.target_id "
        f"AND s.scorer_id=? WHERE (s.status IS NULL OR (s.status='failed' AND s.attempts<?)) {where} "
        "ORDER BY d.available_at DESC", (scorer.scorer_id, MAX_ATTEMPTS, *params))
    out = []
    for doc_id, target_id, lang, title, body in rows:
        target = by_id[target_id]
        task = "company" if target.kind == "equity" else "power"
        if task in scorer.tasks and lang in scorer.langs:
            out.append(ScoreRequest(doc_id=doc_id, target_id=target_id, target_name=target.name, lang=lang,
                                    task=task, text=f"{title}. {(body or '')[:1200]}"))
    return out


def run(conn, scorer, targets, batch=16, limit=None, progress=None):
    pending = requests_for(conn, scorer, targets)[:limit]
    with conn:
        conn.execute("INSERT OR REPLACE INTO scorer VALUES (?,?,?,?,?,?)", (
            scorer.scorer_id, scorer.info["model"], scorer.info["revision"], scorer.info["quant"],
            scorer.info["prompt_hash"], platform.node()))
    failed = 0
    for i in range(0, len(pending), batch):
        results = scorer.score(pending[i:i + batch])
        with conn:  # un lote = una transaccion: interrumpir no deja duplicados
            conn.executemany(
                "INSERT INTO score VALUES (?,?,?,?,?,?,?,?,1) ON CONFLICT DO UPDATE SET "
                "direction=excluded.direction, relevance=excluded.relevance, event=excluded.event, "
                "status=excluded.status, seconds=excluded.seconds, attempts=attempts+1",
                [(r.doc_id, r.target_id, scorer.scorer_id, r.direction, r.relevance, r.event, r.status,
                  r.seconds) for r in results])
        failed += sum(r.status == "failed" for r in results)
        if progress:
            progress(min(i + batch, len(pending)), len(pending))
    return len(pending), failed
