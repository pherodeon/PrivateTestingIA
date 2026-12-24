"""Capa de sentimiento: posicionamiento, narrativa y texto corporativo.

La señal de noticias se agota en días y aquí se decide una vez al mes, así que la
narrativa solo actúa en extremos y como veto. El diario personal vive en ``ledger``.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .config import SentimentConfig
from .data import DataBundle, monthly_matrix
from .macro import composite_z


@dataclass(frozen=True)
class MarketMood:
    z: float | None
    label: str
    quality_tilt: float
    detail: dict[str, float]


def market_mood(view: DataBundle, cfg: SentimentConfig) -> MarketMood:
    """Lectura contraria: euforia inclina a calidad; miedo extremo, a valor."""
    z, detail = composite_z(view, cfg.positioning, 120, cfg.min_history_months)
    if z is None:
        return MarketMood(None, "sin datos", 0.0, detail)
    if z >= cfg.extreme_market_z:
        return MarketMood(z, "euforia", cfg.market_tilt, detail)
    if z <= -cfg.extreme_market_z:
        return MarketMood(z, "miedo extremo", -cfg.market_tilt, detail)
    return MarketMood(z, "normal", 0.0, detail)


def _trailing_z(frame: pd.DataFrame, history: int, min_history: int) -> pd.DataFrame:
    """Z de cada mes frente a los meses anteriores del mismo activo, sin incluirse."""
    past = frame.shift(1).rolling(history, min_periods=min_history)
    return (frame - past.mean()) / past.std().where(lambda s: s > 1e-12)


def asset_sentiment(view: DataBundle, cfg: SentimentConfig) -> pd.DataFrame:
    """Señales por activo: narrativa, atención, cambio de tono corporativo y vetos."""
    tickers = view.universe["ticker"]
    columns = ["narrative_z", "attention_z", "corporate_z", "veto_crowded", "veto_shock"]
    out = pd.DataFrame(index=pd.Index(tickers, name="ticker"), columns=columns, dtype=float)
    out[["veto_crowded", "veto_shock"]] = False
    out[["veto_crowded", "veto_shock"]] = out[["veto_crowded", "veto_shock"]].astype(bool)

    tri = monthly_matrix(view.prices, "tri")
    if tri.empty:
        return out
    t = tri.index[-1]

    window = t - pd.DateOffset(months=cfg.history_months + cfg.shock_cooldown_months + 2)
    recent_news = view.news.loc[view.news["date"] > window]
    if not recent_news.empty:
        news = recent_news.assign(month=recent_news["date"] + pd.offsets.MonthEnd(0))
        grouped = news.groupby(["month", "ticker"])
        volume = grouped["volume"].sum().unstack("ticker")
        weighted = (news["tone"] * news["volume"]).groupby([news["month"], news["ticker"]]).sum()
        tone = (weighted.unstack("ticker") / volume.where(volume > 0)).sort_index()
        narrative = _trailing_z(tone, cfg.history_months, cfg.min_history_months)
        attention = _trailing_z(np.log1p(volume.sort_index()), cfg.history_months,
                                cfg.min_history_months)
        if t in narrative.index:
            out["narrative_z"] = narrative.loc[t].reindex(out.index)
            out["attention_z"] = attention.loc[t].reindex(out.index)

        loud = attention >= cfg.extreme_attention_z
        shock = (narrative <= -cfg.extreme_narrative_z) & loud
        recent = shock.loc[shock.index <= t].tail(cfg.shock_cooldown_months + 1).any(axis=0)
        out["veto_shock"] = recent.reindex(out.index, fill_value=False).astype(bool)

        if t in narrative.index and len(tri) >= 4:
            ret_3m = (tri.iloc[-1] / tri.iloc[-4] - 1).reindex(out.index)
            hot = ret_3m >= ret_3m.quantile(cfg.crowded_return_quantile)
            euphoric = (narrative.loc[t] >= cfg.extreme_narrative_z) & (
                attention.loc[t] >= cfg.extreme_attention_z
            )
            crowded = euphoric.reindex(out.index, fill_value=False).astype(bool) & hot
            out["veto_crowded"] = crowded

    if not view.corporate.empty:
        c = view.corporate.sort_values(["ticker", "date", "available_date"])
        c = c.drop_duplicates(["ticker", "date"], keep="last")
        limit = t - pd.DateOffset(months=cfg.corporate_max_age_months)
        delta_by_row = c["tone"] - c.groupby("ticker")["tone"].shift(1)
        last_rows = c.assign(delta=delta_by_row).groupby("ticker").tail(1).set_index("ticker")
        delta = last_rows["delta"].where(last_rows["date"] >= limit)
        std = delta.std()
        if np.isfinite(std) and std > 1e-12:
            out["corporate_z"] = ((delta - delta.mean()) / std).clip(-3, 3).reindex(out.index)
    return out
