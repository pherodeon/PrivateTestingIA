import json
import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS doc (doc_id TEXT PRIMARY KEY, source TEXT, lang TEXT, title TEXT, body TEXT,
  url TEXT, published_at TEXT, precision TEXT, first_seen_at TEXT, content_hash TEXT,
  available_at TEXT, quality TEXT, group_id TEXT);
CREATE TABLE IF NOT EXISTS doc_target (doc_id TEXT, target_id TEXT, rule TEXT, relevance INTEGER,
  PRIMARY KEY (doc_id, target_id));
CREATE TABLE IF NOT EXISTS score (doc_id TEXT, target_id TEXT, scorer_id TEXT, direction INTEGER,
  relevance INTEGER, event TEXT, status TEXT, seconds REAL, attempts INTEGER,
  PRIMARY KEY (doc_id, target_id, scorer_id));
CREATE TABLE IF NOT EXISTS scorer (scorer_id TEXT PRIMARY KEY, model TEXT, revision TEXT, quant TEXT,
  prompt_hash TEXT, host TEXT);
CREATE TABLE IF NOT EXISTS market_day (target_id TEXT, date TEXT, payload TEXT,
  PRIMARY KEY (target_id, date));
CREATE TABLE IF NOT EXISTS feature_day (target_id TEXT, date TEXT, feature_set TEXT, payload TEXT,
  PRIMARY KEY (target_id, date, feature_set));
CREATE TABLE IF NOT EXISTS validation (scorer_id TEXT, task TEXT, f1 REAL, low REAL, high REAL, n INTEGER,
  PRIMARY KEY (scorer_id, task));
CREATE TABLE IF NOT EXISTS run (run_id TEXT PRIMARY KEY, created TEXT, git_commit TEXT, config TEXT,
  data TEXT, results TEXT, holdout INTEGER);
"""


def connect(path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=60)
    conn.executescript(SCHEMA)
    return conn


def put_market(conn, target_id, frame):
    with conn:
        conn.executemany("INSERT OR REPLACE INTO market_day VALUES (?,?,?)", [
            (target_id, str(day)[:10], json.dumps(row)) for day, row in
            zip(frame.index, frame.astype(object).where(frame.notna(), None).to_dict("records"), strict=True)])


def get_market(conn, target_id):
    import pandas as pd

    rows = conn.execute("SELECT date, payload FROM market_day WHERE target_id=? ORDER BY date",
                        (target_id,)).fetchall()
    frame = pd.DataFrame([json.loads(p) for _, p in rows], index=[d for d, _ in rows])
    return frame.astype(float) if len(frame) else frame


def backup(source, destination):
    """Copia con la API de backup de SQLite y comprueba que se puede abrir."""
    Path(destination).parent.mkdir(parents=True, exist_ok=True)
    src, dst = sqlite3.connect(source), sqlite3.connect(destination)
    try:
        src.backup(dst)
        ok = dst.execute("PRAGMA integrity_check").fetchone()[0]
    finally:
        src.close()
        dst.close()
    if ok != "ok":
        raise RuntimeError(f"copia corrupta: {ok}")
