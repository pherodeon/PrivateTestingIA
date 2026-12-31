"""Variables diarias. N: ninguna de texto. M: conteos. L: conteos y sentimiento.

Este es el unico modulo que lee noticias para el estudio, y siempre con available_at <= corte.
"""
from datetime import timedelta
from typing import Protocol

import numpy as np
import pandas as pd

from senti import clock

WINDOWS = {"24h": timedelta(hours=24), "7d": timedelta(days=7)}
COUNTS = [f"{n}_{w}" for w in WINDOWS for n in ("unique", "total", "failed")]
SENTIMENT = [f"{n}_{w}" for w in WINDOWS for n in ("sent", "neg")]
COLUMNS = {"N": [], "M": COUNTS, "L": COUNTS + SENTIMENT}


class FeatureSet(Protocol):
    name: str

    def build(self, target, cutoff) -> dict[str, float]: ...


def load_docs(conn, target_id, scorer_id=None):
    frame = pd.read_sql_query(
        "SELECT d.doc_id, d.available_at, d.group_id, dt.relevance AS link_relevance, s.direction, "
        "s.relevance, s.status FROM doc_target dt JOIN doc d USING (doc_id) "
        "LEFT JOIN score s ON s.doc_id=dt.doc_id AND s.target_id=dt.target_id AND s.scorer_id=? "
        "WHERE dt.target_id=? AND d.available_at IS NOT NULL", conn, params=(scorer_id, target_id))
    frame["available_at"] = pd.to_datetime(frame["available_at"], utc=True, format="ISO8601")
    frame = frame.sort_values(["available_at", "doc_id"], ignore_index=True)
    frame["novel"] = ~frame["group_id"].duplicated()
    return frame


def aggregate(docs, cutoff):
    cutoff = pd.Timestamp(cutoff)
    times = docs["available_at"]
    out = {}
    for name, width in WINDOWS.items():
        lo, hi = times.searchsorted(cutoff - width, "right"), times.searchsorted(cutoff, "right")
        window = docs.iloc[lo:hi]
        scored = window[window["novel"] & (window["status"] == "ok")]
        weight = scored["relevance"].fillna(scored["link_relevance"]).astype(float)
        direction = scored["direction"].astype(float)
        out[f"unique_{name}"] = float(np.log1p(window["novel"].sum()))
        out[f"total_{name}"] = float(np.log1p(len(window)))
        out[f"failed_{name}"] = float(np.log1p((window["status"] == "failed").sum()))
        out[f"sent_{name}"] = float((direction * weight).sum() / weight.sum()) if weight.sum() else 0.0
        out[f"neg_{name}"] = float((direction < 0).mean()) if len(scored) else 0.0
    return out


class Features:
    def __init__(self, conn, name, scorer_id=None):
        self.conn, self.name, self.scorer_id, self.cache = conn, name, scorer_id, {}

    def docs(self, target_id):
        if target_id not in self.cache:
            self.cache[target_id] = load_docs(self.conn, target_id, self.scorer_id)
        return self.cache[target_id]

    def build(self, target, cutoff):
        values = aggregate(self.docs(target.id), cutoff)
        return {k: values[k] for k in COLUMNS[self.name]}


def daily(docs, market, days):
    """Todas las variables de texto para una lista de fechas 'YYYY-MM-DD'."""
    rows = [aggregate(docs, clock.cutoff(market, pd.Timestamp(d).date())) for d in days]
    return pd.DataFrame(rows, index=list(days), columns=COUNTS + SENTIMENT)


def permute_sentiment(docs, seed):
    """Placebo de contenido: baraja el sentimiento entre noticias del mismo mes; conteos intactos."""
    rng = np.random.default_rng(seed)
    out = docs.copy()
    columns = ["direction", "relevance", "link_relevance"]
    scored = out[out["status"] == "ok"]
    for _, group in scored.groupby(scored["available_at"].dt.strftime("%Y-%m")):
        out.loc[group.index, columns] = group[columns].to_numpy()[rng.permutation(len(group))]
    return out
