"""Cotizaciones diarias (Yahoo Finance)."""
import pandas as pd
import yfinance as yf


def fetch(ticker, start):
    raw = yf.download(ticker, start=start, progress=False, auto_adjust=False, actions=True,
                      multi_level_index=False)
    if raw.empty:
        raise ValueError(f"sin cotizaciones para {ticker}")
    frame = pd.DataFrame({"open": raw["Open"], "close": raw["Close"], "volume": raw["Volume"],
                          "dividend": raw.get("Dividends", 0.0)})
    frame.index = frame.index.strftime("%Y-%m-%d")
    return frame.dropna(subset=["open", "close"])
