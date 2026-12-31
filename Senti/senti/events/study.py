"""Estudio de acontecimientos. Contrastes fijados antes de ver las puntuaciones cruzadas con precios.

Principal: |retorno anormal en [t0, t0+1]| / volatilidad, importancia >= 2 frente a <= 1.
Secundarios: retorno anormal con el signo previsto en [t0, t0+1] y deriva [t0+2, t0+5].
Placebo: las mismas noticias fechadas 20 sesiones antes.
"""
import json
from datetime import time
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import statsmodels.api as sm

from senti.events import collect
from senti.sources import equity

# sufijo: (indice, zona, cierre)
MARKETS = {"MC": ("^IBEX", "Europe/Madrid", 17.5), "DE": ("^GDAXI", "Europe/Berlin", 17.5),
           "PA": ("^FCHI", "Europe/Paris", 17.5), "AS": ("^AEX", "Europe/Amsterdam", 17.5),
           "MI": ("FTSEMIB.MI", "Europe/Rome", 17.5), "BR": ("^BFX", "Europe/Brussels", 17.5),
           "T": ("^N225", "Asia/Tokyo", 15.5), "HK": ("^HSI", "Asia/Hong_Kong", 16.0),
           "": ("^GSPC", "America/New_York", 16.0)}


def market_of(ticker):
    return MARKETS[ticker.rsplit(".", 1)[1] if "." in ticker else ""]


def first_session(published, sessions, ticker):
    """Primera sesion cuyo cierre es posterior a la publicacion."""
    _, zone, close = market_of(ticker)
    local = pd.Timestamp(published).tz_convert(ZoneInfo(zone))
    day = local.strftime("%Y-%m-%d")
    after_close = local.time() >= time(int(close), int(close % 1 * 60))
    return int(np.searchsorted(sessions, day, side="right" if after_close else "left"))


def abnormal_returns(stock, index):
    """Retorno anormal diario; beta de 120 sesiones que acaban 11 antes. Devuelve (ar, sigma)."""
    both = pd.concat([stock["close"].pct_change(), index["close"].pct_change()], axis=1, keys=["r", "m"]).dropna()
    beta = (both["r"].rolling(120).cov(both["m"]) / both["m"].rolling(120).var()).shift(11)
    ar = both["r"] - beta * both["m"]
    return ar, ar.rolling(120).std().shift(11)


def measure(ar, sigma, i, direction):
    if i < 0 or i + 5 >= len(ar) or not np.isfinite(sigma.iloc[i]):
        return None
    reaction, drift = ar.iloc[i:i + 2].sum(), ar.iloc[i + 2:i + 6].sum()
    return {"size": abs(reaction) / (sigma.iloc[i] * np.sqrt(2)), "signed": direction * reaction,
            "drift": direction * drift}


def mean_ci(values, groups, x=None):
    """Media (o diferencia segun x) con errores agrupados por fecha."""
    design = np.ones((len(values), 1)) if x is None else sm.add_constant(np.asarray(x, float))
    result = sm.OLS(np.asarray(values, float), design).fit(
        cov_type="cluster", cov_kwds={"groups": pd.factorize(np.asarray(groups))[0]})
    low, high = result.conf_int()[-1]
    return {"value": float(result.params[-1]), "low": float(low), "high": float(high),
            "p": float(result.pvalues[-1]), "n": len(values)}


def load_events():
    events = {e["id"]: e for e in json.loads((collect.DATA / "candidates.json").read_text(encoding="utf-8"))}
    for path in sorted(collect.DATA.glob("scores*.json")):
        for score in json.loads(path.read_text(encoding="utf-8")):
            if score["id"] in events:
                events[score["id"]].update(score)
    return [e for e in events.values() if "importance" in e]


def build(events, shift=0):
    cache, rows = {}, []

    def prices(ticker):
        if ticker not in cache:
            try:
                frame = equity.fetch(ticker, "2023-06-01")
                cache[ticker] = frame[frame.index <= str(collect.END)]
            except ValueError:
                cache[ticker] = None
        return cache[ticker]

    for e in events:
        if not e["about"]:
            continue
        stock, index = prices(e["ticker"]), prices(market_of(e["ticker"])[0])
        if stock is None or index is None:
            continue
        ar, sigma = abnormal_returns(stock, index)
        i = first_session(e["published"], ar.index.to_numpy(), e["ticker"]) - shift
        got = measure(ar, sigma, i, e["direction"])
        if got:
            rows.append(e | got | {"date": ar.index[i]})
    return pd.DataFrame(rows)


def summarize(frame):
    high = frame["importance"] >= 2
    signed = frame[high & (frame["direction"] != 0)]
    out = {"events": len(frame), "high": int(high.sum()),
           "size_by_importance": frame.groupby("importance")["size"].agg(["count", "mean", "median"]).to_dict("index"),
           "size_high_minus_low": mean_ci(frame["size"], frame["date"], high),
           "signed_reaction": mean_ci(signed["signed"], signed["date"]),
           "drift": mean_ci(signed["drift"], signed["date"]),
           "hit_rate": float((signed["signed"] > 0).mean())}
    surprise = frame[high]
    out["surprise_slope"] = mean_ci(surprise["size"], surprise["date"], surprise["surprise"])
    out["sector_signed"] = signed.groupby("sector")["signed"].agg(["count", "mean"]).to_dict("index")
    return out


def run():
    events = load_events()
    real, placebo = build(events), build(events, shift=20)
    out = {"scored": len(events), "real": summarize(real), "placebo": summarize(placebo)}
    (collect.DATA / "results.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    real.to_csv(collect.DATA / "events.csv", sep=";", index=False, encoding="utf-8-sig")
    return out


if __name__ == "__main__":
    print(json.dumps(run(), indent=1))
