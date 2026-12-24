"""Capa predictiva: ranking transversal a 12 meses con validación walk-forward.

Dos protecciones importan más que el algoritmo:
- Purga: una muestra solo entrena si su etiqueta ya se había realizado en la fecha de ajuste.
- Compuerta: el modelo pesa cero hasta batir al score simple con evidencia estadística.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .config import ModelConfig

FEATURES = [
    "value_z", "quality_z", "fund_z", "mom_12_1", "rev_1m", "vol_12m", "drawdown_12m",
    "narrative_z", "attention_z", "corporate_z",
    "growth_z", "inflation_z", "credit_z", "valuation_z", "mood_z",
]


def make_estimator(cfg: ModelConfig):
    """LightGBM si está instalado; si no, el gradient boosting de scikit-learn."""
    try:
        from lightgbm import LGBMRegressor

        return LGBMRegressor(
            n_estimators=cfg.n_estimators, learning_rate=cfg.learning_rate,
            num_leaves=cfg.num_leaves, min_child_samples=cfg.min_child_samples,
            subsample=0.7, subsample_freq=1, colsample_bytree=0.7, reg_lambda=10.0,
            random_state=cfg.seed, n_jobs=-1, deterministic=True, force_col_wise=True,
            verbosity=-1,
        )
    except ImportError:
        from sklearn.ensemble import HistGradientBoostingRegressor

        return HistGradientBoostingRegressor(
            max_iter=cfg.n_estimators, learning_rate=cfg.learning_rate,
            max_leaf_nodes=cfg.num_leaves, min_samples_leaf=cfg.min_child_samples,
            l2_regularization=10.0, random_state=cfg.seed,
        )


def add_labels(panel: pd.DataFrame, tri: pd.DataFrame, horizon: int) -> pd.DataFrame:
    """Añade el rango del retorno futuro. Una baja se cuenta con su último valor."""
    forward = tri.ffill().shift(-horizon) / tri.ffill() - 1
    long = forward.stack(future_stack=True).rename("forward_return").rename_axis(
        ["date", "ticker"]
    )
    out = panel.merge(long.reset_index(), on=["date", "ticker"], how="left")
    out["label"] = out.groupby("date")["forward_return"].rank(pct=True) - 0.5
    out["label_date"] = out["date"] + pd.offsets.MonthEnd(horizon)
    return out


def training_set(panel: pd.DataFrame, t: pd.Timestamp) -> pd.DataFrame:
    """Muestras cuya etiqueta se conocía en ``t``."""
    return panel.loc[(panel["label_date"] <= t) & panel["label"].notna()]


def walk_forward(panel: pd.DataFrame, cfg: ModelConfig) -> pd.DataFrame:
    """Predicciones fuera de muestra para cada fecha, reajustando cada pocos meses."""
    dates = sorted(panel["date"].unique())
    predictions: list[pd.DataFrame] = []
    estimator = None
    since_fit = cfg.refit_every_months
    for t in dates:
        train = training_set(panel, t)
        ready = train["date"].nunique() >= cfg.min_train_months
        if ready and (estimator is None or since_fit >= cfg.refit_every_months):
            estimator = make_estimator(cfg)
            estimator.fit(train[FEATURES], train["label"])
            since_fit = 0
        since_fit += 1
        if estimator is None:
            continue
        current = panel.loc[panel["date"] == t]
        predictions.append(
            pd.DataFrame({
                "date": t, "ticker": current["ticker"].values,
                "model_pred": estimator.predict(current[FEATURES]),
            })
        )
    if not predictions:
        return pd.DataFrame(columns=["date", "ticker", "model_pred"])
    return pd.concat(predictions, ignore_index=True)


def newey_west_tstat(series: pd.Series, lags: int) -> float:
    """Estadístico t robusto al solapamiento de etiquetas de 12 meses."""
    x = series.dropna().to_numpy(dtype=float)
    n = len(x)
    if n < 3:
        return float("nan")
    e = x - x.mean()
    variance = float(e @ e) / n
    for lag in range(1, min(lags, n - 1) + 1):
        variance += 2 * (1 - lag / (lags + 1)) * float(e[lag:] @ e[:-lag]) / n
    if variance <= 0:
        return float("nan")
    return float(x.mean() / np.sqrt(variance / n))


def _rank_ic(frame: pd.DataFrame, column: str) -> pd.Series:
    valid = frame.dropna(subset=[column, "label"])
    return valid.groupby("date").apply(
        lambda g: g[column].rank().corr(g["label"].rank()) if len(g) >= 5 else np.nan,
        include_groups=False,
    )


def ic_table(panel: pd.DataFrame, oos: pd.DataFrame) -> pd.DataFrame:
    """IC por fecha de modelo y score. ``model_gate`` solo usa los ya realizados."""
    columns = ["ic_model", "ic_score", "label_date"]
    if panel.empty or oos.empty:
        return pd.DataFrame(columns=columns)
    merged = panel.merge(oos, on=["date", "ticker"], how="inner")
    table = pd.DataFrame({"ic_model": _rank_ic(merged, "model_pred"),
                          "ic_score": _rank_ic(merged, "fund_z")})
    table["label_date"] = merged.groupby("date")["label_date"].first()
    return table


@dataclass(frozen=True)
class GateResult:
    active: bool
    months: int
    mean_ic_model: float
    mean_ic_score: float
    tstat: float


def model_gate(table: pd.DataFrame, t: pd.Timestamp, cfg: ModelConfig) -> GateResult:
    """Compara modelo y score usando solo resultados ya realizados en ``t``."""
    realised = table.loc[table["label_date"] <= t]
    difference = (realised["ic_model"] - realised["ic_score"]).dropna()
    if difference.empty:
        return GateResult(False, 0, float("nan"), float("nan"), float("nan"))
    tstat = newey_west_tstat(difference, cfg.horizon_months - 1)
    months = len(difference)
    active = (
        months >= cfg.gate_min_months and np.isfinite(tstat) and tstat >= cfg.gate_min_tstat
    )
    return GateResult(bool(active), months, float(realised["ic_model"].mean()),
                      float(realised["ic_score"].mean()), tstat)
