"""Prepara contextos, panel de entrenamiento y predicciones fuera de muestra."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .config import Config
from .data import DataBundle, monthly_matrix
from .decision import MonthContext, build_context
from .fundamentals import score_fundamentals
from .model import FEATURES, add_labels, walk_forward


@dataclass(frozen=True)
class Prepared:
    contexts: dict[pd.Timestamp, MonthContext]
    panel: pd.DataFrame
    oos: pd.DataFrame


def _price_features(tri: pd.DataFrame) -> pd.DataFrame:
    returns = tri.pct_change(fill_method=None)
    features = {
        "mom_12_1": tri.shift(1) / tri.shift(12) - 1,
        "rev_1m": returns,
        "vol_12m": returns.rolling(12, min_periods=6).std(),
        "drawdown_12m": tri / tri.rolling(12, min_periods=6).max() - 1,
    }
    return pd.concat(
        {k: v.stack(future_stack=True) for k, v in features.items()}, axis=1
    ).rename_axis(["date", "ticker"]).reset_index()


def _context_rows(ctx: MonthContext, cfg: Config) -> pd.DataFrame:
    scores = score_fundamentals(ctx.metrics, cfg.fundamentals)
    if scores.empty:
        return pd.DataFrame()
    rows = scores[["value_z", "quality_z", "fund_z"]].join(
        ctx.sentiment[["narrative_z", "attention_z", "corporate_z"]]
    )
    rows = rows.assign(
        date=ctx.date, growth_z=ctx.regime.growth_z, inflation_z=ctx.regime.inflation_z,
        credit_z=ctx.regime.credit_z, valuation_z=ctx.regime.valuation_z, mood_z=ctx.mood.z,
    )
    return rows.rename_axis("ticker").reset_index()


def prepare(bundle: DataBundle, cfg: Config, last: pd.Timestamp | None = None) -> Prepared:
    """Construye todo fecha a fecha, sin más información que la conocida en cada una."""
    dates = bundle.month_ends()
    if last is not None:
        dates = dates[dates <= pd.Timestamp(last)]
    if len(dates) == 0:
        raise ValueError("No hay fechas de precios hasta la fecha pedida.")
    contexts = {t: build_context(bundle.asof(t), t, cfg) for t in dates}
    rows = [r for r in (_context_rows(c, cfg) for c in contexts.values()) if not r.empty]
    if not rows:
        # Sin cuentas no hay panel ni modelo, pero la decisión puede caer en la referencia.
        empty_panel = pd.DataFrame(columns=["date", "ticker", *FEATURES, "label", "label_date"])
        empty_oos = pd.DataFrame(columns=["date", "ticker", "model_pred"])
        return Prepared(contexts, empty_panel, empty_oos)

    tri = monthly_matrix(bundle.prices.loc[bundle.prices["date"] <= dates[-1]], "tri")
    panel = pd.concat(rows, ignore_index=True).merge(
        _price_features(tri), on=["date", "ticker"], how="left"
    )
    panel[FEATURES] = panel[FEATURES].astype(float).replace([np.inf, -np.inf], np.nan)
    panel = add_labels(panel, tri, cfg.model.horizon_months)
    return Prepared(contexts, panel, walk_forward(panel, cfg.model))
