"""Simulador de yfinance con el mismo formato de respuesta, para probar sin red."""

from __future__ import annotations

import zlib

import numpy as np
import pandas as pd

from inversion_mensual.realdata import DataUnavailable

FX = {"USD": 1.10, "GBP": 0.85, "CHF": 0.95}
PERIODS = pd.to_datetime(["2025-12-31", "2024-12-31", "2023-12-31", "2022-12-31",
                          "2021-12-31"])
SPLIT_DATE = pd.Timestamp("2025-06-02")


def default_specs(n_eur: int = 8) -> dict[str, dict]:
    specs = {
        "IWDA.AS": {"currency": "EUR", "quoteType": "ETF", "longName": "iShares MSCI World"},
        "BBB.L": {"currency": "GBp", "financialCurrency": "USD", "country": "United Kingdom",
                  "sector": "Energy"},
        "CCC.SW": {"currency": "CHF", "financialCurrency": "CHF", "country": "Switzerland",
                   "sector": "Healthcare"},
        "AAA.MC": {"currency": "EUR", "financialCurrency": "EUR", "country": "Spain",
                   "sector": "Industrials", "split": 2.0},
        "BANK.MC": {"currency": "EUR", "financialCurrency": "EUR", "country": "Spain",
                    "sector": "Financial Services", "bank": True},
    }
    sectors = ["Industrials", "Utilities", "Technology", "Consumer Defensive", "Healthcare",
               "Basic Materials", "Energy", "Communication Services"]
    for i in range(n_eur):
        specs[f"E{i:02d}.PA"] = {"currency": "EUR", "financialCurrency": "EUR",
                                 "country": "France", "sector": sectors[i % len(sectors)]}
    for spec in specs.values():
        spec.setdefault("quoteType", "EQUITY")
    return specs


class FakeYahoo:
    def __init__(self, end: str = "2026-12-07", specs: dict | None = None,
                 failing: tuple[str, ...] = (), pretty: bool = False,
                 ebit_bump: dict[str, float] | None = None, extra_period: bool = False):
        self.end = pd.Timestamp(end)
        self.specs = specs or default_specs()
        self.failing = set(failing)
        self.pretty = pretty
        self.ebit_bump = ebit_bump or {}
        self.extra_period = extra_period
        self.calls: list[tuple[str, str]] = []

    def _seed(self, ticker: str) -> int:
        return zlib.crc32(ticker.encode())

    def history(self, ticker: str, start: str) -> pd.DataFrame:
        self.calls.append(("history", ticker))
        if ticker in self.failing:
            raise DataUnavailable(f"{ticker}: simulado")
        # La serie siempre nace en 2010, así no depende de la fecha de inicio pedida.
        all_days = pd.bdate_range("2010-01-01", self.end, tz="Europe/Madrid")
        days = all_days
        if ticker.startswith("EUR") and ticker.endswith("=X"):
            rate = FX[ticker[3:6]]
            return pd.DataFrame({"Close": rate, "Adj Close": rate, "Stock Splits": 0.0},
                                index=days)
        rng = np.random.default_rng(self._seed(ticker))
        steps = rng.normal(0.0003, 0.012, len(days))
        close = 40 * np.exp(np.cumsum(steps))
        adj = close * np.exp(np.arange(len(days)) * 0.0001)  # Dividendos reinvertidos.
        splits = np.zeros(len(days))
        if self.specs[ticker].get("split"):
            splits[np.searchsorted(days.tz_localize(None), SPLIT_DATE)] = self.specs[ticker]["split"]
        frame = pd.DataFrame({"Open": close, "Close": close, "Adj Close": adj,
                              "Volume": 1e6, "Dividends": 0.0, "Stock Splits": splits},
                             index=days)
        if ticker.endswith(".SW"):
            frame = frame.iloc[:-1]  # Último día del mes sin cotización.
        return frame.loc[frame.index.tz_localize(None) >= pd.Timestamp(start)]

    def info(self, ticker: str) -> dict:
        self.calls.append(("info", ticker))
        if ticker in self.failing:
            raise DataUnavailable(f"{ticker}: simulado")
        spec = self.specs[ticker]
        info = {k: v for k, v in spec.items() if k not in ("split", "bank")}
        info.setdefault("longName", f"Compañía {ticker}")
        if spec["quoteType"] == "EQUITY":
            info["sharesOutstanding"] = 2e8 if spec.get("split") else 1e8
            last = float(self.history(ticker, "2026-01-01")["Close"].iloc[-1])
            info["marketCap"] = info["sharesOutstanding"] * last * spec.get("cap_error", 1.0)
        return info

    def statements(self, ticker: str) -> dict[str, pd.DataFrame]:
        self.calls.append(("statements", ticker))
        spec = self.specs[ticker]
        k = 1 + self._seed(ticker) % 7 / 3
        periods = PERIODS
        if self.extra_period:
            periods = pd.DatetimeIndex([pd.Timestamp("2026-12-31"), *PERIODS])
        cols = list(periods)

        def row(values):
            return [*values, np.nan] if len(values) == len(cols) - 1 else values

        n = len(cols) - 1  # El último periodo llega vacío, como en Yahoo.
        years = np.array([d.year for d in cols[:n]])
        growth = 1 + 0.05 * (years - 2022)  # Misma cifra por ejercicio en cada descarga.
        bump = self.ebit_bump.get(ticker, 1.0)
        ebit = 4e8 * k * growth
        ebit[1 if self.extra_period else 0] *= bump
        income = {
            "TotalRevenue": row(3e9 * k * growth),
            "NetIncomeCommonStockholders": row(2.5e8 * k * growth),
        }
        if not spec.get("bank"):
            income["GrossProfit"] = row(1.2e9 * k * growth)
            income["EBIT"] = row(ebit)
        shares = np.full(n, 1e8)
        if spec.get("split"):
            dates = np.array(cols[:n])
            shares = np.where(dates > SPLIT_DATE, 2e8, 1e8)
        balance = {
            "StockholdersEquity": row(2e9 * k * growth),
            "TotalAssets": row(5e9 * k * growth),
            "TotalDebt": row(np.full(n, 1e9 * k)),
            "CashAndCashEquivalents": row(np.full(n, 4e8 * k)),
            "OrdinarySharesNumber": row(shares),
        }
        cashflow = {
            "OperatingCashFlow": row(5e8 * k * growth),
            "CapitalExpenditure": row(np.full(n, -2e8 * k)),
        }
        if ticker != "CCC.SW":  # Sin dividendos: Yahoo omite la línea.
            cashflow["CashDividendsPaid"] = row(-1e8 * k * growth)

        def frame(data):
            out = pd.DataFrame(data, index=cols).T
            if self.pretty:
                out.index = [{"EBIT": "EBIT"}.get(i, __import__("re").sub(
                    r"(?<!^)(?=[A-Z])", " ", i)) for i in out.index]
            return out

        return {"income": frame(income), "balance": frame(balance), "cashflow": frame(cashflow)}
