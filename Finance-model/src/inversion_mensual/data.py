"""Contrato de datos y vista point-in-time.

Regla central del proyecto: ninguna capa lee ``DataBundle`` directamente al decidir.
Todas reciben ``bundle.asof(t)``, que elimina lo que no se conocía en la fecha ``t``.
La prueba ``test_point_in_time`` altera todo el futuro y exige la misma decisión.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

UNIVERSE_COLS = ["ticker", "name", "sector", "country", "asset_type", "start_date", "end_date"]
PRICE_COLS = ["date", "ticker", "close", "tri"]
FUNDAMENTAL_COLS = [
    "ticker", "period_end", "available_date", "revenue", "gross_profit", "ebit", "net_income",
    "fcf", "equity", "assets", "debt", "cash", "dividends", "shares_out",
]
MACRO_COLS = ["series", "date", "available_date", "value"]
NEWS_COLS = ["ticker", "date", "tone", "volume"]
CORPORATE_COLS = ["ticker", "date", "available_date", "tone"]

_TABLES = {
    "universe": (UNIVERSE_COLS, ["start_date", "end_date"]),
    "prices": (PRICE_COLS, ["date"]),
    "fundamentals": (FUNDAMENTAL_COLS, ["period_end", "available_date"]),
    "macro": (MACRO_COLS, ["date", "available_date"]),
    "news": (NEWS_COLS, ["date"]),
    "corporate": (CORPORATE_COLS, ["date", "available_date"]),
}


class DataContractError(ValueError):
    """Los datos de entrada no cumplen el contrato."""


@dataclass(frozen=True)
class DataBundle:
    universe: pd.DataFrame
    prices: pd.DataFrame
    fundamentals: pd.DataFrame
    macro: pd.DataFrame
    news: pd.DataFrame
    corporate: pd.DataFrame

    def asof(self, t: pd.Timestamp) -> DataBundle:
        """Devuelve solo lo observable en ``t``. Es la única puerta de lectura al decidir."""
        t = pd.Timestamp(t)
        u = self.universe
        active = (u["start_date"] <= t) & (u["end_date"].isna() | (u["end_date"] > t))
        universe = u.loc[active].copy()
        # Una baja futura no se conocía en t.
        universe["end_date"] = pd.NaT
        return DataBundle(
            universe=universe,
            prices=self.prices.loc[self.prices["date"] <= t],
            fundamentals=self.fundamentals.loc[self.fundamentals["available_date"] <= t],
            macro=self.macro.loc[self.macro["available_date"] <= t],
            news=self.news.loc[self.news["date"] <= t],
            corporate=self.corporate.loc[self.corporate["available_date"] <= t],
        )

    def month_ends(self) -> pd.DatetimeIndex:
        return pd.DatetimeIndex(sorted(self.prices["date"].unique()))


def monthly_matrix(prices: pd.DataFrame, column: str) -> pd.DataFrame:
    """Matriz fecha × ticker con el último valor de cada mes."""
    if prices.empty:
        return pd.DataFrame()
    months = prices["date"].dt.to_period("M").dt.to_timestamp("M").dt.normalize()
    p = prices.assign(month=months).sort_values("date", kind="stable")
    last = p.drop_duplicates(["month", "ticker"], keep="last")
    return last.pivot(index="month", columns="ticker", values=column).sort_index()


def validate(bundle: DataBundle) -> list[str]:
    """Lanza error ante fallos graves y devuelve avisos de calidad."""
    warnings: list[str] = []
    for table, (cols, _) in _TABLES.items():
        missing = sorted(set(cols) - set(getattr(bundle, table).columns))
        if missing:
            raise DataContractError(f"Tabla '{table}': faltan columnas {missing}")

    f = bundle.fundamentals
    if (f["available_date"] <= f["period_end"]).any():
        raise DataContractError(
            "fundamentals: available_date debe ser posterior a period_end; "
            "un dato no puede publicarse antes de cerrar el periodo"
        )
    m = bundle.macro
    if (m["available_date"] < m["date"]).any():
        raise DataContractError("macro: hay valores disponibles antes de su fecha de referencia")
    c = bundle.corporate
    if (c["available_date"] < c["date"]).any():
        raise DataContractError("corporate: hay valores disponibles antes de su fecha")

    p = bundle.prices
    if p.duplicated(["date", "ticker"]).any():
        raise DataContractError("prices: filas duplicadas por fecha y ticker")
    if (p["close"] <= 0).any() or (p["tri"] <= 0).any():
        raise DataContractError("prices: close y tri deben ser positivos")

    unknown = sorted(set(p["ticker"]) - set(bundle.universe["ticker"]))
    if unknown:
        raise DataContractError(f"prices: tickers fuera del universo {unknown[:5]}")

    if bundle.universe["end_date"].notna().sum() == 0:
        warnings.append(
            "El universo no contiene ninguna baja: posible sesgo de supervivencia en el backtest."
        )
    return warnings


def load_bundle(directory: str | Path) -> DataBundle:
    """Carga las seis tablas desde CSV o Parquet con nombres fijos."""
    directory = Path(directory)
    tables: dict[str, pd.DataFrame] = {}
    for table, (cols, dates) in _TABLES.items():
        parquet, csv = directory / f"{table}.parquet", directory / f"{table}.csv"
        if parquet.exists():
            df = pd.read_parquet(parquet)
        elif csv.exists():
            df = pd.read_csv(csv)
        elif table in {"news", "corporate"}:
            df = pd.DataFrame(columns=cols)  # El sentimiento por activo es opcional.
        else:
            raise DataContractError(f"No encuentro {table}.parquet ni {table}.csv en {directory}")
        for column in dates:
            if column in df:
                df[column] = pd.to_datetime(df[column])
        tables[table] = df
    bundle = DataBundle(**tables)
    validate(bundle)
    return bundle


def robust_z_array(x: np.ndarray, clip: float = 3.0) -> np.ndarray:
    """Z robusta con mediana y MAD. Resiste los extremos de ratios contables."""
    valid = x[np.isfinite(x)]
    if valid.size == 0:
        return np.full(x.shape, np.nan)
    median = np.median(valid)
    scale = np.median(np.abs(valid - median)) * 1.4826
    if scale < 1e-12:
        scale = valid.std(ddof=1) if valid.size > 1 else 0.0
    if not np.isfinite(scale) or scale < 1e-12:
        return np.where(np.isfinite(x), 0.0, np.nan)
    return np.clip((x - median) / scale, -clip, clip)


def robust_z(values: pd.Series, clip: float = 3.0) -> pd.Series:
    x = pd.to_numeric(values, errors="coerce").to_numpy(dtype=float)
    return pd.Series(robust_z_array(x, clip), index=values.index)
