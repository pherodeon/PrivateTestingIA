"""Mercado sintético con la verdad conocida, para probar el sistema.

Con ``signal=1`` valor, calidad y extremos de sentimiento predicen retornos; con
``signal=0`` no predicen nada. Si el sistema encuentra ventaja con ``signal=0``, tiene
un fallo. Ningún resultado sobre estos datos dice nada del mercado real.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .data import DataBundle

SECTORS = ["Utilities", "Financials", "Industrials", "Healthcare", "Consumer", "Technology",
           "Materials"]
COUNTRIES = ["ES", "FR", "DE", "IT", "NL", "CH"]
BENCHMARK = "ETF_GLOBAL"


def make_synthetic(seed: int = 7, signal: float = 1.0, months: int = 216,
                   n_stocks: int = 60, start: str = "2008-01-31") -> DataBundle:
    rng = np.random.default_rng(seed)
    dates = pd.date_range(start, periods=months, freq="ME")
    tickers = [f"S{i:03d}" for i in range(n_stocks)]

    # Estado macro y mercado.
    growth = np.zeros(months)
    for m in range(1, months):
        growth[m] = 0.93 * growth[m - 1] + rng.normal(0, 0.35)
    market = rng.normal(0.0075, 0.04, months) + 0.006 * growth
    crash = rng.random(months) < 0.015
    market[crash] -= rng.uniform(0.08, 0.2, crash.sum())

    # Valor y calidad latentes, persistentes y con varianza unidad.
    rho, shock_std = 0.985, np.sqrt(1 - 0.985**2)
    value, quality = np.zeros((months, n_stocks)), np.zeros((months, n_stocks))
    value[0], quality[0] = rng.normal(size=(2, n_stocks))
    for m in range(1, months):
        value[m] = rho * value[m - 1] + rng.normal(0, shock_std, n_stocks)
        quality[m] = rho * quality[m - 1] + rng.normal(0, shock_std, n_stocks)

    alpha = signal * 0.07 / 12 * (0.5 * value + 0.5 * quality)
    idio = rng.normal(0, 0.06, (months, n_stocks))
    beta = rng.uniform(0.7, 1.3, n_stocks)

    # Extremos de noticias: euforia y shock anticipan debilidad si hay señal.
    crowded = rng.random((months, n_stocks)) < 0.004
    shock = rng.random((months, n_stocks)) < 0.004
    event_return = 0.15 * crowded - 0.12 * shock
    after_event = np.zeros((months, n_stocks))
    for offset in (1, 2, 3):
        after_event[offset:] += (-0.04 * crowded[:-offset] - 0.03 * shock[:-offset]) * signal

    returns = market[:, None] * beta + alpha + idio + event_return + after_event

    # Altas y bajas.
    first = np.zeros(n_stocks, dtype=int)
    late = rng.random(n_stocks) < 0.15
    first[late] = rng.integers(1, months // 2, late.sum())
    last = np.full(n_stocks, months - 1)
    for i in range(n_stocks):
        for m in range(first[i] + 24, months - 1):
            if rng.random() < 0.0015 + 0.002 * (quality[m, i] < -1):
                last[i] = m
                returns[m, i] = -0.6
                break

    price_rows, fundamental_rows, news_rows, corporate_rows, universe_rows = [], [], [], [], []
    initial_price = np.exp(rng.normal(3.6, 0.9, n_stocks))
    shares_out = np.exp(rng.normal(19.5, 1.0, n_stocks)).round()

    for i, ticker in enumerate(tickers):
        span = np.arange(first[i], last[i] + 1)
        tri = initial_price[i] * np.cumprod(1 + returns[span, i])
        dividend_drag = 1.002 ** (span - first[i])
        close = tri / dividend_drag
        universe_rows.append({
            "ticker": ticker, "name": f"Compañía {ticker}", "sector": SECTORS[i % len(SECTORS)],
            "country": COUNTRIES[i % len(COUNTRIES)], "asset_type": "stock",
            "start_date": dates[first[i]],
            "end_date": dates[last[i] + 1] if last[i] < months - 1 else pd.NaT,
        })
        price_rows.append(pd.DataFrame({"date": dates[span], "ticker": ticker,
                                        "close": close, "tri": tri}))

        for position, m in enumerate(span):
            date = dates[m]
            if date.month == 12:
                market_cap = close[position] * shares_out[i]
                v, q = value[m, i], quality[m, i]
                assets = market_cap * rng.uniform(1.0, 1.4)
                equity = market_cap * max(0.5 + 0.12 * v, 0.1)
                fundamental_rows.append({
                    "ticker": ticker, "period_end": date,
                    "available_date": date + pd.Timedelta(days=int(rng.integers(60, 110))),
                    "revenue": assets * 0.8,
                    "gross_profit": assets * (0.3 + 0.1 * q + rng.normal(0, 0.01)),
                    "ebit": market_cap * (0.08 + 0.02 * v + rng.normal(0, 0.004)),
                    "net_income": equity * (0.12 + 0.05 * q + rng.normal(0, 0.02)),
                    "fcf": market_cap * (0.05 + 0.015 * v + rng.normal(0, 0.004)),
                    "equity": equity, "assets": assets,
                    "debt": assets * max(0.3 - 0.08 * q, 0.02), "cash": assets * 0.1,
                    "dividends": market_cap * max(0.025 + 0.01 * v, 0.0),
                    "shares_out": shares_out[i],
                })
            tone = 0.3 * idio[m, i] / 0.06 + rng.normal(0, 0.3) + 4 * crowded[m, i] - 4 * shock[m, i]
            volume = 30 * np.exp(rng.normal(0, 0.3)) * (6 if crowded[m, i] or shock[m, i] else 1)
            news_rows.append((ticker, date, tone, volume))
            if date.month in (2, 5, 8, 11):
                corporate_rows.append((ticker, date, date, 0.5 * quality[m, i]
                                       + rng.normal(0, 0.3)))

    universe_rows.append({
        "ticker": BENCHMARK, "name": "ETF global de referencia", "sector": "Fondo",
        "country": "IE", "asset_type": "etf", "start_date": dates[0], "end_date": pd.NaT,
    })
    # La referencia replica el universo, bajas incluidas, menos un coste anual del 0,2 %.
    alive = (np.arange(months)[:, None] >= first) & (np.arange(months)[:, None] <= last)
    universe_return = np.nanmean(np.where(alive, returns, np.nan), axis=1)
    benchmark_tri = 25 * np.cumprod(1 + universe_return - 0.002 / 12)
    price_rows.append(pd.DataFrame({"date": dates, "ticker": BENCHMARK,
                                    "close": benchmark_tri, "tri": benchmark_tri}))

    return DataBundle(
        universe=pd.DataFrame(universe_rows),
        prices=pd.concat(price_rows, ignore_index=True),
        fundamentals=pd.DataFrame(fundamental_rows),
        macro=_macro_table(dates, growth, market, rng),
        news=pd.DataFrame(news_rows, columns=["ticker", "date", "tone", "volume"]),
        corporate=pd.DataFrame(corporate_rows,
                               columns=["ticker", "date", "available_date", "tone"]),
    )


def _macro_table(dates: pd.DatetimeIndex, growth: np.ndarray, market: np.ndarray,
                 rng: np.random.Generator) -> pd.DataFrame:
    n = len(dates)
    equity_level = np.cumprod(1 + market)
    trailing = pd.Series(market).rolling(3, min_periods=1).sum().to_numpy()
    inflation_rate = 0.002 + np.cumsum(rng.normal(0, 0.00012, n)).clip(-0.002, 0.004)
    series = {
        "INDPRO": 100 * np.cumprod(1 + 0.001 + 0.002 * growth + rng.normal(0, 0.002, n)),
        "T10Y2Y": 1.0 + 0.5 * growth + rng.normal(0, 0.1, n),
        "UNRATE": 8 - 0.6 * growth + rng.normal(0, 0.1, n),
        "CPIAUCSL": 100 * np.cumprod(1 + inflation_rate + rng.normal(0, 0.001, n)),
        "BAMLH0A0HYM2": np.clip(4.5 - 1.2 * growth - 8 * trailing + rng.normal(0, 0.2, n), 1.5, None),
        "CAPE": 20 * equity_level / np.exp(np.linspace(0, np.log(equity_level[-1]), n)),
        "VIXCLS": np.clip(19 - 2 * growth - 60 * trailing + rng.normal(0, 1.5, n), 9, None),
        "BULL_BEAR": 4 * trailing * 10 + rng.normal(0, 4, n),
    }
    rows = []
    for name, values in series.items():
        lag = pd.Timedelta(days=20 if name in ("INDPRO", "UNRATE", "CPIAUCSL") else 1)
        rows.append(pd.DataFrame({"series": name, "date": dates, "available_date": dates + lag,
                                  "value": values}))
        if name == "INDPRO":  # Revisión posterior, para ejercitar las añadas.
            revised = values * (1 + rng.normal(0, 0.002, n))
            rows.append(pd.DataFrame({"series": name, "date": dates,
                                      "available_date": dates + pd.Timedelta(days=60),
                                      "value": revised}))
    return pd.concat(rows, ignore_index=True)
