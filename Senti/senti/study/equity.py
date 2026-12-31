"""H1: retorno anormal apertura-cierre. Panel con efectos fijos y errores agrupados por fecha."""
import numpy as np
import pandas as pd
import statsmodels.api as sm

CONTROLS = ["prev_return", "volatility", "volume", "dividend_day"]


def frame_for(prices, index, estimation=120, gap=10):
    """Retorno anormal y controles. Los controles usan solo informacion de sesiones anteriores."""
    p, m = prices, index.reindex(prices.index)
    ret, market = p["close"] / p["open"] - 1, m["close"] / m["open"] - 1
    cov = ret.rolling(estimation).cov(market)
    beta = (cov / market.rolling(estimation).var()).shift(gap + 1)
    alpha = (ret.rolling(estimation).mean().shift(gap + 1)
             - beta * market.rolling(estimation).mean().shift(gap + 1))
    close_close = p["close"].pct_change()
    volume = np.log1p(p["volume"])
    return pd.DataFrame({
        "abnormal": ret - (alpha + beta * market), "raw": ret,
        "overnight": p["open"] / p["close"].shift(1) - 1,
        "prev_return": close_close.shift(1),
        "volatility": close_close.rolling(20).std().shift(1),
        "volume": (volume - volume.rolling(20).mean()).shift(1),
        "dividend_day": (p["dividend"] > 0).astype(float)}, index=p.index)


def independent(x):
    """Quita columnas constantes o combinacion exacta de otras (p. ej. unicas == totales sin repetidas)."""
    keep = []
    for column in x.columns:
        if np.linalg.matrix_rank(x[keep + [column]].to_numpy(float)) > len(keep):
            keep.append(column)
    return x[keep]


def fit(panel, columns):
    """OLS con dummies por empresa y errores agrupados por fecha."""
    dummies = pd.get_dummies(panel["ticker"], prefix="fe", dtype=float)
    x = pd.concat([panel[CONTROLS + columns].astype(float), dummies], axis=1)
    x = independent(x[sorted(x.columns, key=lambda c: not c.startswith("fe_"))])
    model = sm.OLS(panel["abnormal"].astype(float), x)
    return model.fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(panel["date"])[0]})


def contrast(panel, base, full):
    """p conjunto y coeficientes (IC 95 %) de lo que `full` anade a `base`."""
    result = fit(panel, full)
    added = [c for c in full if c not in base and c in result.params.index]
    if not added:
        return None
    test = result.wald_test(", ".join(f"{c} = 0" for c in added), use_f=True, scalar=True)
    interval = result.conf_int()
    return {"p": float(test.pvalue), "n": int(result.nobs), "dates": int(panel["date"].nunique()),
            "coef": {c: [float(result.params[c]), float(interval.loc[c, 0]), float(interval.loc[c, 1])]
                     for c in added}}


def backtest(panel, columns, costs_bp, operable, min_dates=120):
    """Ventana creciente: compra o vende segun el signo previsto. Coste por operacion, ida y vuelta."""
    dates = sorted(panel["date"].unique())
    trades = []
    for i in range(min_dates, len(dates), 20):
        train = panel[panel["date"] < dates[i]]
        test = panel[panel["date"].isin(dates[i:i + 20]) & panel["ticker"].isin(operable)]
        params = fit(train, columns).params
        x = pd.concat([test[CONTROLS + columns].astype(float),
                       pd.get_dummies(test["ticker"], prefix="fe", dtype=float)], axis=1)
        predicted = x.reindex(columns=params.index, fill_value=0.0) @ params
        trades.append(pd.DataFrame({"date": test["date"], "pnl": np.sign(predicted) * test["raw"]}))
    if not trades:
        return {}
    pnl = pd.concat(trades)
    gross = float(pnl["pnl"].mean())
    return {"trades": len(pnl), "gross_bp": gross * 1e4,
            "net_bp": {str(c): gross * 1e4 - 2 * c for c in costs_bp}}
