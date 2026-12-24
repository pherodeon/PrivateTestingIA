"""Capa de fundamentales: score de valor y calidad neutral por sector."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .config import FundamentalsConfig
from .data import DataBundle, monthly_matrix, robust_z, robust_z_array


def _safe_div(a: pd.Series, b: pd.Series) -> pd.Series:
    return a / b.where(b > 0)


def _latest_reports(view: DataBundle, t: pd.Timestamp, cfg: FundamentalsConfig) -> pd.DataFrame:
    """Último informe conocido por ticker; una reexpresión sustituye a la versión anterior."""
    f = view.fundamentals
    if f.empty:
        return f
    f = f.sort_values(["ticker", "period_end", "available_date"])
    f = f.drop_duplicates(["ticker", "period_end"], keep="last")
    latest = f.groupby("ticker").tail(1)
    limit = t - pd.DateOffset(months=cfg.max_age_months)
    return latest.loc[latest["period_end"] >= limit]


def _earnings_stability(view: DataBundle) -> pd.Series:
    """Menos la dispersión de la rentabilidad sobre activos en los últimos cinco informes."""
    f = view.fundamentals.sort_values(["ticker", "period_end", "available_date"])
    f = f.drop_duplicates(["ticker", "period_end"], keep="last")
    roa = _safe_div(f["net_income"], f["assets"])
    last_five = roa.groupby(f["ticker"]).tail(5)
    grouped = last_five.groupby(f.loc[last_five.index, "ticker"])
    std = grouped.std()
    return (-std).where(grouped.count() >= 3)


def compute_metrics(view: DataBundle, t: pd.Timestamp, cfg: FundamentalsConfig) -> pd.DataFrame:
    """Calcula ratios con el precio de ``t`` y las cuentas conocidas en ``t``."""
    t = pd.Timestamp(t)
    reports = _latest_reports(view, t, cfg)
    stocks = view.universe.loc[view.universe["asset_type"] == "stock"]
    reports = reports.loc[reports["ticker"].isin(stocks["ticker"])]
    if reports.empty:
        return pd.DataFrame()

    close = monthly_matrix(view.prices, "close")
    if close.empty:
        return pd.DataFrame()
    last_close = close.iloc[-1]
    r = reports.set_index("ticker").join(stocks.set_index("ticker")[["sector", "country"]])
    r["price"] = last_close.reindex(r.index)
    r = r.loc[r["price"].notna()]

    market_cap = r["price"] * r["shares_out"]
    enterprise_value = market_cap + r["debt"] - r["cash"]
    financial = r["sector"].isin(cfg.financial_sectors)

    out = pd.DataFrame(index=r.index)
    out["sector"], out["country"], out["price"] = r["sector"], r["country"], r["price"]
    # En financieras el EV y el apalancamiento clásico no significan lo mismo.
    out["earnings_yield"] = _safe_div(r["ebit"], enterprise_value).where(
        ~financial, _safe_div(r["net_income"], market_cap)
    )
    out["fcf_yield"] = _safe_div(r["fcf"], market_cap).where(~financial)
    out["book_to_price"] = _safe_div(r["equity"], market_cap)
    out["dividend_yield"] = _safe_div(r["dividends"], market_cap)
    out["roe"] = _safe_div(r["net_income"], r["equity"])
    out["gross_profitability"] = _safe_div(r["gross_profit"], r["assets"]).where(~financial)
    out["balance_strength"] = _safe_div(r["cash"] - r["debt"], r["assets"]).where(~financial)
    out["earnings_stability"] = _earnings_stability(view).reindex(out.index)
    return out


def _sector_neutral_z(metric: pd.Series, sector: pd.Series, shrinkage: float) -> pd.Series:
    """Z por sector, encogida hacia la global cuando el sector tiene pocas compañías."""
    values = metric.to_numpy(dtype=float)
    global_z = robust_z_array(values)
    result = global_z.copy()
    labels = sector.to_numpy()
    for label in pd.unique(labels):
        mask = labels == label
        group = values[mask]
        k = np.isfinite(group).sum() / (np.isfinite(group).sum() + shrinkage)
        result[mask] = k * robust_z_array(group) + (1 - k) * global_z[mask]
    return pd.Series(result, index=metric.index)


def score_fundamentals(
    metrics: pd.DataFrame, cfg: FundamentalsConfig, quality_tilt: float = 0.0
) -> pd.DataFrame:
    """Devuelve value_z, quality_z y fund_z. ``quality_tilt`` positivo favorece calidad."""
    if metrics.empty:
        return pd.DataFrame(columns=["value_z", "quality_z", "fund_z", "eligible"])
    names = [*cfg.value_metrics, *cfg.quality_metrics]
    z = pd.DataFrame(
        {m: _sector_neutral_z(metrics[m], metrics["sector"], cfg.sector_shrinkage) for m in names},
        index=metrics.index,
    )
    out = pd.DataFrame(index=metrics.index)
    out["value_z"] = robust_z(z[list(cfg.value_metrics)].mean(axis=1))
    out["quality_z"] = robust_z(z[list(cfg.quality_metrics)].mean(axis=1))
    value_weight = float(np.clip(cfg.value_weight - quality_tilt, 0.0, 1.0))
    out["fund_z"] = value_weight * out["value_z"] + (1 - value_weight) * out["quality_z"]
    coverage = z.notna().mean(axis=1)
    # Las financieras no informan tres ratios: su cobertura se mide sobre los aplicables.
    applicable = metrics.notna()[names].groupby(metrics["sector"]).transform("max").mean(axis=1)
    out["eligible"] = (coverage / applicable.clip(lower=1e-9)) >= cfg.min_coverage
    return out
