"""Capa macro: clasifica el régimen. Orienta el reparto valor/calidad, no da órdenes."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from .config import MacroConfig
from .data import DataBundle


def latest_known_series(view: DataBundle, series: str) -> pd.Series:
    """Serie mensual con la última añada de cada observación conocida en la vista."""
    m = view.macro.loc[view.macro["series"] == series]
    if m.empty:
        return pd.Series(dtype=float)
    m = m.sort_values(["date", "available_date"]).drop_duplicates("date", keep="last")
    s = m.set_index("date")["value"].astype(float)
    return s.groupby(s.index + pd.offsets.MonthEnd(0)).last()


def transform(series: pd.Series, how: str) -> pd.Series:
    if how == "level":
        return series
    if how == "yoy":
        return series.pct_change(12, fill_method=None)
    if how == "chg6":
        return series.diff(6)
    raise ValueError(f"Transformación desconocida: {how}")


def composite_z(
    view: DataBundle,
    components: tuple[tuple[Any, ...], ...],
    history_months: int,
    min_history_months: int,
) -> tuple[float | None, dict[str, float]]:
    """Media de z de cada serie frente a su propia historia conocida."""
    detail: dict[str, float] = {}
    for name, sign, how in components:
        s = transform(latest_known_series(view, name), how).dropna().tail(history_months)
        if len(s) < min_history_months:
            continue
        std = s.std()
        if not np.isfinite(std) or std < 1e-12:
            continue
        detail[name] = float(np.clip(sign * (s.iloc[-1] - s.mean()) / std, -3, 3))
    return (float(np.mean(list(detail.values()))) if detail else None), detail


@dataclass(frozen=True)
class Regime:
    label: str
    growth_z: float | None
    inflation_z: float | None
    credit_z: float | None
    valuation_z: float | None
    quality_tilt: float
    detail: dict[str, float]


def classify_regime(view: DataBundle, cfg: MacroConfig) -> Regime:
    pillars = {
        name: composite_z(view, getattr(cfg, name), cfg.history_months, cfg.min_history_months)
        for name in ("growth", "inflation", "credit", "valuation")
    }
    growth, inflation = pillars["growth"][0], pillars["inflation"][0]
    credit, valuation = pillars["credit"][0], pillars["valuation"][0]
    if growth is None or inflation is None:
        label = "sin datos suficientes"
    elif growth >= 0:
        label = "expansión con inflación" if inflation >= 0 else "expansión desinflacionista"
    else:
        label = "estanflación" if inflation >= 0 else "desaceleración desinflacionista"

    stress = 0.0 if credit is None else max(credit, 0.0)
    expensive = 0.0 if valuation is None else max(valuation, 0.0)
    weak = 0.0 if growth is None else -growth
    tilt = float(np.clip(0.05 * (stress + expensive + weak), -cfg.max_tilt, cfg.max_tilt))
    detail = {k: v for _, (_, d) in pillars.items() for k, v in d.items()}
    return Regime(label, growth, inflation, credit, valuation, tilt, detail)
