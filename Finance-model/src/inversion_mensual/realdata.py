"""Adaptador a datos reales gratuitos: Yahoo Finance (yfinance) y FRED.

Genera en una carpeta las seis tablas del contrato de ``data.py``. Reglas:

- Todo en euros. Los precios se convierten con el tipo de cambio de cada mes y las cuentas
  con el de su fecha de cierre.
- Yahoo no da la fecha de publicación de las cuentas. Se usa la primera vez que el dato se
  descargó o el plazo legal (cierre + 120 días), lo que ocurra antes. Las dos son cotas
  superiores, así que un dato nunca aparece antes de cuando se conocía.
- Cada descarga añade cuentas nuevas y reexpresiones sin borrar las anteriores. El histórico
  point-in-time crece mes a mes.
- Las acciones de cada informe se ajustan por los splits posteriores. Así cuadran con los
  precios de Yahoo, que ya vienen ajustados.
"""

from __future__ import annotations

import json
import os
import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

import numpy as np
import pandas as pd
import requests

from .config import Config, DataConfig
from .data import FUNDAMENTAL_COLS, MACRO_COLS, PRICE_COLS, UNIVERSE_COLS, load_bundle, validate
from .sources import fetch_fred

NUMERIC_FIELDS = FUNDAMENTAL_COLS[3:]
MONEY_FIELDS = [f for f in NUMERIC_FIELDS if f != "shares_out"]

# Etiquetas de yfinance para cada campo, por orden de preferencia.
FIELD_SOURCES: dict[str, list[tuple[str, str]]] = {
    "revenue": [("income", "TotalRevenue"), ("income", "OperatingRevenue")],
    "gross_profit": [("income", "GrossProfit")],
    "ebit": [("income", "EBIT"), ("income", "OperatingIncome")],
    "net_income": [("income", "NetIncomeCommonStockholders"), ("income", "NetIncome")],
    "fcf": [("cashflow", "FreeCashFlow")],
    "equity": [("balance", "StockholdersEquity"), ("balance", "CommonStockEquity")],
    "assets": [("balance", "TotalAssets")],
    "debt": [("balance", "TotalDebt")],
    "cash": [("balance", "CashAndCashEquivalents"),
             ("balance", "CashCashEquivalentsAndShortTermInvestments"),
             ("balance", "CashCashEquivalentsAndFederalFundsSold")],
    "dividends": [("cashflow", "CashDividendsPaid"), ("cashflow", "CommonStockDividendPaid")],
    "shares_out": [("balance", "OrdinarySharesNumber"), ("balance", "ShareIssued")],
}

SECTOR_MAP = {"Financial Services": "Financials", "Financial": "Financials"}
ASSET_TYPES = {"EQUITY": "stock", "ETF": "etf", "MUTUALFUND": "etf"}
COUNTRY_ISO = {
    "Spain": "ES", "France": "FR", "Italy": "IT", "Germany": "DE", "Netherlands": "NL",
    "Switzerland": "CH", "United Kingdom": "GB", "Belgium": "BE", "Portugal": "PT",
    "Ireland": "IE", "Luxembourg": "LU", "Austria": "AT", "Finland": "FI", "Denmark": "DK",
    "Sweden": "SE", "Norway": "NO", "Greece": "GR", "Poland": "PL", "United States": "US",
    "Jersey": "JE", "Bermuda": "BM",
}
SPEC_COLUMNS = ["ticker", "name", "sector", "country", "asset_type", "currency", "end_date"]


class DataUnavailable(RuntimeError):
    """La fuente no devolvió el dato pedido."""


class MarketClient(Protocol):
    def history(self, ticker: str, start: str) -> pd.DataFrame:
        """Diario con ``Close`` ajustado por splits, ``Adj Close`` y ``Stock Splits``."""

    def info(self, ticker: str) -> dict[str, Any]:
        """Metadatos: currency, financialCurrency, quoteType, sector, country, nombre."""

    def statements(self, ticker: str) -> dict[str, pd.DataFrame]:
        """Estados anuales ``income``, ``balance`` y ``cashflow``: filas = partidas."""


class YahooClient:
    """Acceso a Yahoo Finance con yfinance, con pausas y reintentos.

    Yahoo no tiene API oficial: puede limitar peticiones o cambiar formatos sin aviso.
    """

    def __init__(self, cfg: DataConfig) -> None:
        import yfinance

        self._yf = yfinance
        self.cfg = cfg

    def _retry(self, what: str, call: Callable[[], Any]) -> Any:
        last: Exception | None = None
        for attempt in range(self.cfg.retries):
            try:
                result = call()
                time.sleep(self.cfg.request_pause_s)
                return result
            except Exception as error:  # noqa: BLE001 - yfinance lanza tipos muy variados
                last = error
                time.sleep(self.cfg.request_pause_s * 4 * 2**attempt)
        raise DataUnavailable(f"{what}: {last}") from last

    def history(self, ticker: str, start: str) -> pd.DataFrame:
        def call() -> pd.DataFrame:
            frame = self._yf.Ticker(ticker).history(
                start=start, auto_adjust=False, actions=True, repair=self.cfg.repair_prices
            )
            if frame is None or frame.empty:
                raise DataUnavailable("Yahoo no devuelve precios")
            return frame

        return self._retry(f"{ticker} precios", call)

    def info(self, ticker: str) -> dict[str, Any]:
        return self._retry(f"{ticker} metadatos", lambda: self._yf.Ticker(ticker).get_info()) or {}

    def statements(self, ticker: str) -> dict[str, pd.DataFrame]:
        handle = self._yf.Ticker(ticker)
        return {
            "income": self._retry(f"{ticker} resultados",
                                  lambda: handle.get_income_stmt(freq="yearly")),
            "balance": self._retry(f"{ticker} balance",
                                   lambda: handle.get_balance_sheet(freq="yearly")),
            "cashflow": self._retry(f"{ticker} flujos",
                                    lambda: handle.get_cash_flow(freq="yearly")),
        }


# --- Utilidades de fechas y divisas -------------------------------------------------------

def month_label(index: pd.Index) -> pd.DatetimeIndex:
    """Fin de mes natural. Une bolsas con distintos últimos días hábiles."""
    dates = pd.DatetimeIndex(index)
    if dates.tz is not None:
        dates = dates.tz_localize(None)
    return dates.normalize() + pd.offsets.MonthEnd(0)


def monthly_last(frame: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    monthly = frame[columns].copy()
    monthly.index = month_label(frame.index)
    return monthly.groupby(level=0).last()


def currency_unit(code: str | None) -> tuple[str, float] | None:
    """Divisa ISO y escala. Londres cotiza en peniques (GBp): 100 GBp = 1 GBP."""
    if not code:
        return None
    if code in ("GBp", "GBX"):
        return "GBP", 0.01
    if code in ("ZAc", "ILA"):
        return {"ZAc": "ZAR", "ILA": "ILS"}[code], 0.01
    return code.upper(), 1.0


def fx_ticker(currency: str) -> str:
    """Par de Yahoo con unidades de ``currency`` por euro."""
    return f"EUR{currency}=X"


def to_eur(values: pd.Series, currency: str, scale: float,
           rates: dict[str, pd.Series]) -> pd.Series:
    """Convierte una serie indexada por fin de mes, con el último cambio conocido."""
    if currency == "EUR":
        return values * scale
    rate = rates[currency]
    aligned = rate.reindex(rate.index.union(values.index)).sort_index().ffill()
    return values * scale / aligned.reindex(values.index).to_numpy()


def split_events(history: pd.DataFrame) -> pd.Series:
    if "Stock Splits" not in history:
        return pd.Series(dtype=float)
    splits = history["Stock Splits"].fillna(0.0)
    splits = splits.loc[splits > 0]
    index = pd.DatetimeIndex(splits.index)
    if index.tz is not None:
        index = index.tz_localize(None)
    return pd.Series(splits.to_numpy(dtype=float), index=index.normalize())


def split_factor_after(splits: pd.Series, period_end: pd.Timestamp) -> float:
    return float(splits.loc[splits.index > period_end].prod()) if len(splits) else 1.0


# --- Estados financieros ------------------------------------------------------------------

def _norm(label: Any) -> str:
    return re.sub(r"[^a-z0-9]", "", str(label).lower())


def _lookup(statements: dict[str, pd.DataFrame]) -> dict[str, dict[str, pd.Series]]:
    """Acepta etiquetas de yfinance en ambos formatos: ``TotalRevenue`` y ``Total Revenue``."""
    table: dict[str, dict[str, pd.Series]] = {}
    for kind, frame in statements.items():
        if frame is None or frame.empty:
            continue
        columns = pd.to_datetime(frame.columns).normalize()
        rows: dict[str, pd.Series] = {}
        for position, label in enumerate(frame.index):
            values = pd.to_numeric(frame.iloc[position], errors="coerce")
            rows.setdefault(_norm(label), pd.Series(values.to_numpy(dtype=float), index=columns))
        table[kind] = rows
    return table


def statement_rows(statements: dict[str, pd.DataFrame], cfg: DataConfig) -> pd.DataFrame:
    """Cuentas anuales en la divisa de la empresa, con un periodo por fila."""
    lookup = _lookup(statements)
    periods = sorted({d for rows in lookup.values() for s in rows.values() for d in s.index})
    out = pd.DataFrame(index=pd.DatetimeIndex(periods, name="period_end"))
    if not periods:
        return out
    for name, sources in FIELD_SOURCES.items():
        column = pd.Series(np.nan, index=out.index)
        for kind, label in sources:
            series = lookup.get(kind, {}).get(_norm(label))
            if series is not None:
                column = column.fillna(series.groupby(level=0).last().reindex(out.index))
        out[name] = column

    cashflow = lookup.get("cashflow", {})
    if "operatingcashflow" in cashflow and "capitalexpenditure" in cashflow:
        fallback = (cashflow["operatingcashflow"] + cashflow["capitalexpenditure"])
        out["fcf"] = out["fcf"].fillna(fallback.groupby(level=0).last().reindex(out.index))
    out["dividends"] = out["dividends"].abs()
    if cfg.dividends_missing_as_zero and cashflow:
        has_cashflow = pd.DataFrame(cashflow).groupby(level=0).last().reindex(out.index)
        out.loc[has_cashflow.notna().any(axis=1), "dividends"] = (
            out["dividends"].fillna(0.0))
    return out.dropna(subset=["revenue", "net_income", "assets"], how="all")


def fundamental_rows(ticker: str, statements: dict[str, pd.DataFrame], currency: str,
                     scale: float, rates: dict[str, pd.Series], splits: pd.Series,
                     cfg: DataConfig) -> pd.DataFrame:
    """Cuentas en euros con acciones ajustadas por splits. Sin fecha de publicación."""
    raw = statement_rows(statements, cfg)
    if raw.empty:
        return pd.DataFrame(columns=["ticker", "period_end", *NUMERIC_FIELDS])
    months = month_label(raw.index)
    for name in MONEY_FIELDS:
        values = pd.Series(raw[name].to_numpy(dtype=float), index=months)
        raw[name] = to_eur(values, currency, scale, rates).to_numpy()
    raw["shares_out"] = raw["shares_out"] * [split_factor_after(splits, d) for d in raw.index]
    out = raw.reset_index()
    out.insert(0, "ticker", ticker)
    return out[["ticker", "period_end", *NUMERIC_FIELDS]]


def merge_fundamentals(existing: pd.DataFrame, fresh: pd.DataFrame, seen_on: pd.Timestamp,
                       cfg: DataConfig) -> pd.DataFrame:
    """Añade periodos nuevos y reexpresiones. Nunca borra ni adelanta lo ya guardado."""
    seen_on = pd.Timestamp(seen_on).normalize()
    fresh = fresh.copy()
    fresh["period_end"] = pd.to_datetime(fresh["period_end"]).astype("datetime64[ns]")
    fresh[NUMERIC_FIELDS] = fresh[NUMERIC_FIELDS].astype(float)
    deadline = fresh["period_end"] + pd.Timedelta(days=cfg.annual_lag_days)
    fresh["available_date"] = deadline.where(deadline < seen_on, seen_on)
    fresh = fresh.loc[fresh["available_date"] > fresh["period_end"], FUNDAMENTAL_COLS]
    if existing is None or existing.empty:
        return fresh.sort_values(["ticker", "period_end"]).reset_index(drop=True)

    latest = (existing.sort_values("available_date")
              .drop_duplicates(["ticker", "period_end"], keep="last")
              .set_index(["ticker", "period_end"]))
    additions = []
    for row in fresh.itertuples(index=False):
        key = (row.ticker, row.period_end)
        if key not in latest.index:
            additions.append(row._asdict())
            continue
        prior = latest.loc[key, NUMERIC_FIELDS].astype(float)
        new = pd.Series({f: getattr(row, f) for f in NUMERIC_FIELDS}, dtype=float)
        both = prior.notna() & new.notna()
        change = (new[both] - prior[both]).abs() / prior[both].abs().clip(lower=1.0)
        if (change > cfg.restatement_tolerance).any():
            record = row._asdict() | {"available_date": seen_on}
            record |= {f: prior[f] for f in NUMERIC_FIELDS if pd.isna(record[f])}
            additions.append(record)
    if not additions:
        return existing.reset_index(drop=True)
    merged = pd.concat([existing, pd.DataFrame(additions)[FUNDAMENTAL_COLS]], ignore_index=True)
    return merged.sort_values(["ticker", "period_end", "available_date"]).reset_index(drop=True)


# --- Universo -----------------------------------------------------------------------------

def read_universe_spec(path: str | Path) -> pd.DataFrame:
    """Lee el CSV del universo. Solo ``ticker`` es obligatorio; el resto corrige a Yahoo."""
    spec = pd.read_csv(path, comment="#", dtype=str, skipinitialspace=True)
    spec.columns = [c.strip() for c in spec.columns]
    if "ticker" not in spec:
        raise ValueError(f"{path}: falta la columna 'ticker'")
    spec = spec.apply(lambda c: c.str.strip()).replace("", np.nan)
    spec = spec.dropna(subset=["ticker"]).drop_duplicates("ticker")
    for column in SPEC_COLUMNS:
        if column not in spec:
            spec[column] = np.nan
    return spec[SPEC_COLUMNS].reset_index(drop=True)


def add_to_universe(path: str | Path, tickers: list[str]) -> list[str]:
    """Añade al final del CSV los que falten, sin tocar lo demás. Devuelve los añadidos."""
    path = Path(path)
    new = [t for t in tickers if t not in set(read_universe_spec(path)["ticker"])]
    if new:
        raw = path.read_text(encoding="utf-8-sig")
        header = next(x for x in raw.splitlines() if x.strip() and not x.startswith("#"))
        lines = [",".join(t if c.strip() == "ticker" else "" for c in header.split(","))
                 for t in new]
        path.write_text("\n".join([raw.rstrip("\r\n"), *lines]) + "\n", encoding="utf-8")
    return new


def _pick(override: Any, value: Any) -> Any:
    return override if isinstance(override, str) and override else value


# --- Macro --------------------------------------------------------------------------------

def macro_series(cfg: Config) -> list[str]:
    names = [c[0] for pillar in ("growth", "inflation", "credit", "valuation")
             for c in getattr(cfg.macro, pillar)]
    names += [c[0] for c in cfg.sentiment.positioning]
    return list(dict.fromkeys(names))


def fetch_macro(cfg: Config, api_key: str) -> tuple[pd.DataFrame, list[str]]:
    """Descarga de FRED las series de la configuración. Un fallo no detiene el resto."""
    frames, warnings = [], []
    for name in macro_series(cfg):
        market = name in cfg.data.market_series
        try:
            frames.append(fetch_fred([name], api_key, cfg.data.macro_start, vintages=not market,
                                     lag_days=cfg.data.market_lag_days))
        except (requests.RequestException, ValueError, KeyError) as error:
            warnings.append(f"FRED {name}: {error}")
    frame = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=MACRO_COLS)
    return frame, warnings


# --- Actualización completa ---------------------------------------------------------------

@dataclass
class UpdateResult:
    quality: pd.DataFrame
    warnings: list[str] = field(default_factory=list)
    directory: Path = Path(".")


@dataclass
class _Raw:
    spec: Any
    info: dict[str, Any]
    history: pd.DataFrame
    statements: dict[str, pd.DataFrame]
    asset_type: str
    price_unit: tuple[str, float]
    fin_unit: tuple[str, float]
    notes: list[str]


def _download(spec: pd.DataFrame, client: MarketClient, cfg: DataConfig,
              quality: dict[str, dict]) -> dict[str, _Raw]:
    raw: dict[str, _Raw] = {}
    for row in spec.itertuples(index=False):
        ticker, notes = row.ticker, []
        quality[ticker] = {"ticker": ticker, "status": "error", "notes": ""}
        try:
            info = client.info(ticker)
        except DataUnavailable as error:
            info, notes = {}, [f"sin metadatos ({error})"]
        try:
            history = client.history(ticker, cfg.prices_start)
        except DataUnavailable as error:
            quality[ticker]["notes"] = f"sin precios: {error}"
            continue
        price_unit = currency_unit(_pick(row.currency, info.get("currency")))
        if price_unit is None:
            quality[ticker]["notes"] = "moneda desconocida: indícala en la columna currency"
            continue
        fin_unit = currency_unit(info.get("financialCurrency")) or (price_unit[0], 1.0)
        quote_type = str(info.get("quoteType", "")).upper()
        asset_type = _pick(row.asset_type, ASSET_TYPES.get(quote_type, "stock"))
        statements: dict[str, pd.DataFrame] = {}
        if asset_type == "stock":
            try:
                statements = client.statements(ticker)
            except DataUnavailable as error:
                notes.append(f"sin cuentas ({error})")
        raw[ticker] = _Raw(row, info, history, statements, asset_type, price_unit, fin_unit,
                           notes)
    return raw


def _load_rates(currencies: set[str], client: MarketClient, cfg: DataConfig,
                warnings: list[str]) -> dict[str, pd.Series]:
    rates = {}
    for currency in sorted(currencies - {"EUR"}):
        try:
            history = client.history(fx_ticker(currency), cfg.prices_start)
            rates[currency] = monthly_last(history, ["Close"])["Close"].dropna()
        except DataUnavailable as error:
            warnings.append(f"Sin tipo de cambio {currency}: {error}")
    return rates


def _price_rows(ticker: str, raw: _Raw, rates: dict[str, pd.Series]) -> pd.DataFrame:
    columns = ["Close", "Adj Close"] if "Adj Close" in raw.history else ["Close"]
    monthly = monthly_last(raw.history, columns).dropna(subset=["Close"])
    adjusted = monthly.get("Adj Close", monthly["Close"]).fillna(monthly["Close"])
    currency, scale = raw.price_unit
    out = pd.DataFrame({
        "date": monthly.index, "ticker": ticker,
        "close": to_eur(monthly["Close"], currency, scale, rates).to_numpy(),
        "tri": to_eur(adjusted, currency, scale, rates).to_numpy(),
    }).dropna()
    return out.loc[(out["close"] > 0) & (out["tri"] > 0), PRICE_COLS]


def _universe_row(ticker: str, raw: _Raw, prices: pd.DataFrame) -> dict[str, Any]:
    info, spec = raw.info, raw.spec
    country_name = info.get("country")
    country = _pick(spec.country, COUNTRY_ISO.get(country_name, country_name or "??"))
    sector = info.get("sector") or ("Fondo" if raw.asset_type == "etf" else "Sin sector")
    return {
        "ticker": ticker,
        "name": _pick(spec.name, info.get("longName") or info.get("shortName") or ticker),
        "sector": _pick(spec.sector, SECTOR_MAP.get(sector, sector)),
        "country": country, "asset_type": raw.asset_type,
        "start_date": prices["date"].min(),
        "end_date": pd.Timestamp(spec.end_date) if isinstance(spec.end_date, str) else pd.NaT,
    }


def _unit_checks(raw: _Raw, prices: pd.DataFrame, latest: pd.Series) -> list[str]:
    """Detecta divisas o unidades mal declaradas, que disparan los ratios sin avisar."""
    notes = []
    market_cap = float(prices.sort_values("date")["close"].iloc[-1]) * latest["shares_out"]
    if not np.isfinite(market_cap) or market_cap <= 0:
        return ["no se puede calcular la capitalización"]
    earnings_yield = latest["net_income"] / market_cap
    book_to_price = latest["equity"] / market_cap
    if abs(earnings_yield) > 0.5 or book_to_price > 10:
        notes.append(f"ratios extremos (beneficio/capitalización {earnings_yield:.0%}, "
                     f"libros/precio {book_to_price:.1f}): revisa divisa y unidades")

    reported = raw.info.get("marketCap")
    last_close = float(raw.history["Close"].dropna().iloc[-1])
    if reported and last_close > 0:
        # Yahoo da marketCap en la moneda de cotización. Con peniques no siempre está claro
        # si usa GBp o GBP, así que se acepta cualquiera de las dos lecturas.
        scale = raw.price_unit[1]
        ours_local = latest["shares_out"] * last_close
        readings = [ours_local / reported] + ([ours_local * scale / reported] if scale != 1 else [])
        if not any(0.67 <= r <= 1.5 for r in readings):
            notes.append("la capitalización no cuadra con la de Yahoo: revisa divisa o acciones")
    return notes


def _quality_row(ticker: str, raw: _Raw, prices: pd.DataFrame,
                 fundamentals: pd.DataFrame) -> dict[str, Any]:
    notes = list(raw.notes)
    row: dict[str, Any] = {
        "ticker": ticker, "asset_type": raw.asset_type, "currency": raw.price_unit[0],
        "financial_currency": raw.fin_unit[0], "price_months": len(prices),
        "last_price": prices["date"].max(), "annual_reports": len(fundamentals),
        "last_period_end": fundamentals["period_end"].max() if len(fundamentals) else pd.NaT,
        "missing": "", "shares_ratio": np.nan,
    }
    if raw.asset_type == "stock":
        if fundamentals.empty:
            notes.append("sin cuentas utilizables")
        else:
            latest = fundamentals.sort_values("period_end").iloc[-1]
            row["missing"] = ", ".join(f for f in NUMERIC_FIELDS if pd.isna(latest[f]))
            reported = raw.info.get("sharesOutstanding")
            if reported and latest["shares_out"] > 0:
                ratio = float(latest["shares_out"] / reported)
                row["shares_ratio"] = ratio
                if not 0.8 <= ratio <= 1.25:
                    notes.append("las acciones no cuadran con Yahoo: revisa splits o recompras")
            notes += _unit_checks(raw, prices, latest)
    row["status"] = "aviso" if notes or row["missing"] else "ok"
    row["notes"] = "; ".join(notes)
    return row


def update(spec_path: str | Path, out_dir: str | Path, cfg: Config,
           client: MarketClient | None = None, today: pd.Timestamp | str | None = None,
           fred_api_key: str | None = None,
           macro_fetcher: Callable[[Config, str], tuple[pd.DataFrame, list[str]]] = fetch_macro,
           ) -> UpdateResult:
    """Descarga todo, lo convierte al contrato y lo guarda en ``out_dir``."""
    data_cfg = cfg.data
    today = pd.Timestamp(today or pd.Timestamp.now(tz="Europe/Madrid").date()).normalize()
    directory = Path(out_dir)
    directory.mkdir(parents=True, exist_ok=True)
    spec = read_universe_spec(spec_path)
    client = client or YahooClient(data_cfg)
    warnings: list[str] = []
    quality: dict[str, dict] = {}

    raw = _download(spec, client, data_cfg, quality)
    currencies = {r.price_unit[0] for r in raw.values()} | {r.fin_unit[0] for r in raw.values()}
    rates = _load_rates(currencies, client, data_cfg, warnings)

    universe, prices, fundamentals = [], [], []
    for ticker, item in raw.items():
        missing_fx = {item.price_unit[0], item.fin_unit[0]} - set(rates) - {"EUR"}
        if missing_fx:
            quality[ticker]["notes"] = f"sin tipo de cambio {', '.join(sorted(missing_fx))}"
            continue
        price_rows = _price_rows(ticker, item, rates)
        if price_rows.empty:
            quality[ticker]["notes"] = "sin precios válidos"
            continue
        fund_rows = fundamental_rows(ticker, item.statements, *item.fin_unit, rates,
                                     split_events(item.history), data_cfg)
        prices.append(price_rows)
        fundamentals.append(fund_rows)
        universe.append(_universe_row(ticker, item, price_rows))
        quality[ticker] = _quality_row(ticker, item, price_rows, fund_rows)

    if not universe:
        raise DataUnavailable("No se ha podido descargar ningún valor del universo")
    universe_df = pd.DataFrame(universe)[UNIVERSE_COLS]
    prices_df = pd.concat(prices, ignore_index=True)
    fresh = pd.concat([f for f in fundamentals if not f.empty] or
                      [pd.DataFrame(columns=["ticker", "period_end", *NUMERIC_FIELDS])],
                      ignore_index=True)

    fund_path = directory / "fundamentals.parquet"
    existing = pd.read_parquet(fund_path) if fund_path.exists() else None
    merged = merge_fundamentals(existing, fresh, today, data_cfg)

    macro_path = directory / "macro.parquet"
    api_key = fred_api_key or os.environ.get("FRED_API_KEY")
    if api_key:
        macro, macro_warnings = macro_fetcher(cfg, api_key)
        warnings += macro_warnings
        macro.to_parquet(macro_path, index=False)
    elif not macro_path.exists():
        pd.DataFrame(columns=MACRO_COLS).to_parquet(macro_path, index=False)
        warnings.append("Sin FRED_API_KEY: no hay datos macro y el régimen saldrá vacío.")
    else:
        warnings.append("Sin FRED_API_KEY: se mantienen los datos macro anteriores.")

    universe_df.to_parquet(directory / "universe.parquet", index=False)
    prices_df.to_parquet(directory / "prices.parquet", index=False)
    merged.to_parquet(fund_path, index=False)

    benchmark = cfg.rules.benchmark_ticker
    if benchmark not in set(universe_df["ticker"]):
        warnings.append(f"La referencia {benchmark} no está en el universo descargado.")
    warnings.append("El universo es tu lista actual: el backtest tendrá sesgo de supervivencia.")
    warnings += validate(load_bundle(directory))

    quality_df = pd.DataFrame(quality.values())
    quality_df.to_csv(directory / "calidad.csv", index=False)
    log_dir = directory / "descargas"
    log_dir.mkdir(exist_ok=True)
    (log_dir / f"{today.date()}.json").write_text(json.dumps({
        "fecha": str(today.date()), "valores": len(universe_df),
        "errores": quality_df.loc[quality_df["status"] == "error", "ticker"].tolist(),
        "informes_anuales": len(merged), "avisos": warnings,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    return UpdateResult(quality_df, list(dict.fromkeys(warnings)), directory)
