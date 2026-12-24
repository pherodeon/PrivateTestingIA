"""Del texto a la tabla ``news``: puntuadores intercambiables y anonimización.

Se anonimiza la empresa antes de puntuar porque lo que un modelo sabe de ella distorsiona
la lectura del texto. En histórico, además, un LLM puede recordar qué pasó después.
"""

from __future__ import annotations

import re
from typing import Protocol

import pandas as pd

_POSITIVE = {
    "beat", "beats", "growth", "record", "raises", "upgrade", "strong", "profit", "surge",
    "supera", "crecimiento", "récord", "eleva", "mejora", "fuerte", "beneficio", "gana",
}
_NEGATIVE = {
    "miss", "misses", "loss", "cut", "cuts", "downgrade", "weak", "fraud", "probe", "lawsuit",
    "pierde", "pérdida", "pérdidas", "recorta", "rebaja", "débil", "fraude", "investigación",
    "demanda", "profit-warning", "quiebra", "ere",
}
_TOKEN = re.compile(r"[\wáéíóúüñ-]+", re.IGNORECASE)


class Scorer(Protocol):
    def score(self, texts: list[str]) -> list[float]:
        """Devuelve un tono en [-1, 1] por texto."""


class LexiconScorer:
    """Línea base sin dependencias. Sirve para validar el flujo, no para decidir con ella."""

    def score(self, texts: list[str]) -> list[float]:
        scores = []
        for text in texts:
            tokens = [t.lower() for t in _TOKEN.findall(text)]
            hits = sum(t in _POSITIVE for t in tokens) - sum(t in _NEGATIVE for t in tokens)
            total = sum(t in _POSITIVE or t in _NEGATIVE for t in tokens)
            scores.append(hits / total if total else 0.0)
        return scores


class TransformerScorer:
    """Clasificador de Hugging Face. Requiere el extra ``nlp``; admite cualquier modelo."""

    def __init__(self, model: str = "ProsusAI/finbert") -> None:
        from transformers import pipeline

        self._pipe = pipeline("text-classification", model=model, top_k=None, truncation=True)

    def score(self, texts: list[str]) -> list[float]:
        out = []
        for labels in self._pipe(texts):
            by_label = {x["label"].lower(): x["score"] for x in labels}
            out.append(by_label.get("positive", 0.0) - by_label.get("negative", 0.0))
        return out


def anonymise(text: str, aliases: list[str]) -> str:
    """Sustituye los nombres de la empresa por un marcador neutro."""
    for alias in sorted(aliases, key=len, reverse=True):
        text = re.sub(rf"\b{re.escape(alias)}\b", "LA EMPRESA", text, flags=re.IGNORECASE)
    return text


def headlines_to_news(
    articles: pd.DataFrame, scorer: Scorer, aliases: dict[str, list[str]] | None = None
) -> pd.DataFrame:
    """Convierte titulares con ``ticker, published_at, title`` en la tabla ``news`` diaria."""
    aliases = aliases or {}
    a = articles.dropna(subset=["title"]).copy()
    a = a.drop_duplicates(["ticker", "title"])
    texts = [anonymise(t, aliases.get(k, [])) for k, t in zip(a["ticker"], a["title"])]
    a["tone"] = scorer.score(texts)
    a["date"] = pd.to_datetime(a["published_at"]).dt.tz_localize(None).dt.normalize()
    daily = a.groupby(["ticker", "date"]).agg(tone=("tone", "mean"), volume=("tone", "size"))
    return daily.reset_index()
