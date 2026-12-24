"""Adaptadores a fuentes públicas. Cada uno devuelve filas del contrato de ``data.py``."""

from __future__ import annotations

import os
import time
from collections.abc import Iterable

import pandas as pd
import requests

FRED_URL = "https://api.stlouisfed.org/fred/series/observations"
GDELT_URL = "https://api.gdeltproject.org/api/v2/doc/doc"
GDELT_MIN_INTERVAL_S = 5.5


def parse_fred(payload: dict, series: str) -> pd.DataFrame:
    """Convierte observaciones con añadas: ``realtime_start`` es la fecha de publicación."""
    rows = [
        (series, o["date"], o["realtime_start"], float(o["value"]))
        for o in payload.get("observations", []) if o.get("value") not in (".", None, "")
    ]
    frame = pd.DataFrame(rows, columns=["series", "date", "available_date", "value"])
    frame["date"] = pd.to_datetime(frame["date"])
    frame["available_date"] = pd.to_datetime(frame["available_date"])
    return frame


def fetch_fred(series: Iterable[str], api_key: str | None = None,
               start: str = "1990-01-01", vintages: bool = True,
               lag_days: int = 1) -> pd.DataFrame:
    """Descarga series de FRED.

    Con ``vintages`` trae todas las añadas de ALFRED. ALFRED no cubre las añadas más
    antiguas de muchas series; en ese tramo la fecha de disponibilidad es la de la primera
    añada guardada: tarde, pero nunca adelantada.

    Sin ``vintages`` trae los valores actuales y fija la disponibilidad en la fecha más
    ``lag_days``. Solo es correcto para series de mercado, que no se revisan.
    """
    api_key = api_key or os.environ.get("FRED_API_KEY")
    if not api_key:
        raise RuntimeError("Falta FRED_API_KEY")
    frames = []
    for name in series:
        offset = 0
        while True:
            params = {
                "series_id": name, "api_key": api_key, "file_type": "json",
                "observation_start": start, "limit": 100_000, "offset": offset,
            }
            if vintages:
                params |= {"realtime_start": "1776-07-04", "realtime_end": "9999-12-31"}
            response = requests.get(FRED_URL, timeout=60, params=params)
            response.raise_for_status()
            payload = response.json()
            frame = parse_fred(payload, name)
            if not vintages:
                frame["available_date"] = frame["date"] + pd.Timedelta(days=lag_days)
            frames.append(frame)
            offset += payload.get("limit", 100_000)
            if offset >= payload.get("count", 0):
                break
    return pd.concat(frames, ignore_index=True)


def parse_gdelt_tone(payload: dict, ticker: str) -> pd.DataFrame:
    rows = [
        (ticker, pd.to_datetime(p["date"], format="%Y%m%dT%H%M%SZ"), float(p["value"]))
        for block in payload.get("timeline", []) for p in block.get("data", [])
    ]
    return pd.DataFrame(rows, columns=["ticker", "date", "value"])


def fetch_gdelt(queries: dict[str, str], start: str, end: str) -> pd.DataFrame:
    """Tono y volumen de GDELT DOC 2.0 por ticker. Respeta el ritmo de una llamada cada 5 s."""

    def call(query: str, mode: str) -> dict:
        response = requests.get(GDELT_URL, timeout=60, params={
            "query": query, "mode": mode, "format": "json",
            "startdatetime": pd.Timestamp(start).strftime("%Y%m%d%H%M%S"),
            "enddatetime": pd.Timestamp(end).strftime("%Y%m%d%H%M%S"),
        })
        response.raise_for_status()
        time.sleep(GDELT_MIN_INTERVAL_S)
        return response.json()

    frames = []
    for ticker, query in queries.items():
        tone = parse_gdelt_tone(call(query, "timelinetone"), ticker).rename(
            columns={"value": "tone"})
        volume = parse_gdelt_tone(call(query, "timelinevolraw"), ticker).rename(
            columns={"value": "volume"})
        frames.append(tone.merge(volume, on=["ticker", "date"], how="outer"))
    frame = pd.concat(frames, ignore_index=True)
    frame["date"] = frame["date"].dt.normalize()
    return frame.groupby(["ticker", "date"], as_index=False).agg(
        tone=("tone", "mean"), volume=("volume", "sum")
    )
