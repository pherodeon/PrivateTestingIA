"""Etiquetas propias: muestra estratificada, F1 macro con remuestreo."""
import numpy as np
import pandas as pd
from sklearn.metrics import f1_score

from senti.domain import ScoreRequest


def sample(conn, targets, n=400, tune=100, seed=7):
    """Reparte por tarea, medio y mes. La columna `label` se rellena a mano con -1, 0 o 1."""
    names = {t.id: t.name for t in targets}
    frame = pd.read_sql_query(
        "SELECT dt.doc_id, dt.target_id, d.source, substr(d.available_at,1,7) AS month, d.title, d.url, "
        "substr(d.body,1,1200) AS body FROM doc_target dt JOIN doc d USING (doc_id) "
        "WHERE d.lang='es' AND d.available_at IS NOT NULL ORDER BY dt.doc_id, dt.target_id", conn)
    frame["task"] = np.where(frame["target_id"] == "ES_POWER", "power", "company")
    frame = frame.sample(frac=1, random_state=seed).drop_duplicates("doc_id")
    picked = []
    for _, group in frame.groupby("task"):
        rank = group.groupby(["source", "month"]).cumcount()
        picked.append(group.iloc[np.argsort(rank.to_numpy(), kind="stable")[: n // 2]])
    out = pd.concat(picked).sample(frac=1, random_state=seed)
    out["split"] = ["tune" if i < tune else "eval" for i in range(len(out))]
    out["target"] = out["target_id"].map(names)
    out["label"] = ""
    return out[["doc_id", "target_id", "task", "split", "target", "label", "title", "url", "body"]]


def macro_f1(truth, predicted, seed=7, rounds=1000):
    truth, predicted = np.asarray(truth), np.asarray(predicted)
    rng = np.random.default_rng(seed)

    def f1(i):
        return f1_score(truth[i], predicted[i], labels=[-1, 0, 1], average="macro", zero_division=0)

    boot = [f1(rng.integers(0, len(truth), len(truth))) for _ in range(rounds)]
    return float(f1(np.arange(len(truth)))), *map(float, np.percentile(boot, [2.5, 97.5]))


def evaluate(conn, scorer, path):
    frame = pd.read_csv(path, sep=";", encoding="utf-8-sig")
    frame = frame[(frame["split"] == "eval") & frame["label"].notna() & frame["task"].isin(scorer.tasks)]
    if frame.empty:
        raise SystemExit("no hay etiquetas de evaluacion rellenas para este puntuador")
    items = [ScoreRequest(doc_id=r.doc_id, target_id=r.target_id, target_name=r.target, task=r.task,
                          text=f"{r.title}. {r.body if isinstance(r.body, str) else ''}")
             for r in frame.itertuples()]
    results = scorer.score(items)
    out = {}
    for task, rows in frame.assign(pred=[r.direction for r in results]).groupby("task"):
        ok = rows.dropna(subset=["pred"])
        f1, low, high = macro_f1(ok["label"].astype(int), ok["pred"].astype(int))
        with conn:
            conn.execute("INSERT OR REPLACE INTO validation VALUES (?,?,?,?,?,?)",
                         (scorer.scorer_id, task, f1, low, high, len(ok)))
        out[task] = {"f1": f1, "low": low, "high": high, "n": len(ok), "failed": len(rows) - len(ok)}
    return out
