"""Precio diario (OMIE), gas (MIBGAS), CO2 (ETC CO2.L) y generacion realizada (REE apidatos)."""
import io
from datetime import date, timedelta

import httpx
import openpyxl
import pandas as pd
import yfinance as yf

H = {"User-Agent": "Mozilla/5.0 (senti; uso personal)"}
OMIE = "https://www.omie.es/es/file-download?parents%5B0%5D=marginalpdbc&filename=marginalpdbc_{:%Y%m%d}.1"
MIBGAS = "https://www.mibgas.es/en/file-access/MIBGAS_Data_{y}.xlsx?path=AGNO_{y}/XLS"
REE = "https://apidatos.ree.es/es/datos/{}?start_date={}T00:00&end_date={}T23:59&time_trunc=day"


def parse_omie(text):
    """Media diaria de Espana (sexta columna). Vale para 24 y 96 periodos."""
    values = [float(p[5]) for line in text.splitlines()
              if len(p := line.split(";")) > 5 and p[0].isdigit()]
    return sum(values) / len(values) if values else None


def prices(days):
    out = {}
    with httpx.Client(headers=H, timeout=60, follow_redirects=True) as client:
        for day in days:
            r = client.get(OMIE.format(day))
            value = parse_omie(r.text) if r.status_code == 200 else None
            if value is not None:
                out[str(day)] = value
    return pd.Series(out, name="price", dtype=float)


def gas(years):
    """Precio de referencia del producto diario D+1, indexado por dia de negociacion."""
    out = {}
    for y in years:
        r = httpx.get(MIBGAS.format(y=y), headers=H, timeout=120, follow_redirects=True)
        r.raise_for_status()
        sheet = openpyxl.load_workbook(io.BytesIO(r.content), read_only=True)["Trading Data PVB&VTP"]
        for row in sheet.iter_rows(min_row=2, values_only=True):
            if row[1] == "GDAES_D+1" and row[6] is not None:
                out[row[0].strftime("%Y-%m-%d")] = float(row[6])
    return pd.Series(out, name="gas", dtype=float).sort_index()


def co2(start):
    raw = yf.download("CO2.L", start=start, progress=False, multi_level_index=False)
    series = raw["Close"].rename("co2")
    series.index = series.index.strftime("%Y-%m-%d")
    return series


def ree(start: date, end: date):
    names = {"Eólica": "wind", "Solar fotovoltaica": "solar", "Nuclear": "nuclear",
             "Generación total": "generation"}
    columns = {}
    first = start
    while first <= end:
        last = min(date(first.year, 12, 31), first + timedelta(days=30), end)
        for path in ("generacion/estructura-generacion", "demanda/evolucion"):
            r = httpx.get(REE.format(path, first, last), headers=H, timeout=60)
            r.raise_for_status()
            for item in r.json()["included"]:
                name = "demand" if path.startswith("demanda") else names.get(item["type"])
                if name:
                    for v in item["attributes"]["values"]:
                        columns.setdefault(name, {})[v["datetime"][:10]] = v["value"]
        first = last + timedelta(days=1)
    return pd.DataFrame(columns).sort_index()
