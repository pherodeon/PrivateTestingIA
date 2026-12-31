"""H2: precio medio diario de Espana con LASSO autorregresivo de ventana movil."""
import warnings

import numpy as np
import pandas as pd
import statsmodels.api as sm
from sklearn.linear_model import LassoLarsIC


def frame_for(price, gas, co2, ree):
    """Fila por dia de entrega D con lo conocido el D-1 a las 11:30.

    Precios hasta D-1 (publicados el D-2); gas, CO2 y generacion realizada hasta D-2.
    """
    days = pd.date_range(price.index.min(), price.index.max()).strftime("%Y-%m-%d")
    p = price.reindex(days)
    out = pd.DataFrame({"price": p}, index=days)
    for lag in (1, 2, 7):
        out[f"price_{lag}"] = p.shift(lag)
    for name, series in (("gas", gas), ("co2", co2)):
        out[name] = series.reindex(days).ffill(limit=7).shift(2)
    for name in ("demand", "wind", "solar", "nuclear"):
        out[name] = ree[name].reindex(days).shift(2)
    weekday = pd.to_datetime(out.index).day_of_week
    for d in range(1, 7):
        out[f"wd{d}"] = (weekday == d).astype(float)
    return out


def rolling_errors(data, columns, min_train=180, window=365):
    """Error absoluto de prevision dia a dia, reentrenando cada dia solo con el pasado."""
    x = data[columns].to_numpy(float)
    y = data["price"].to_numpy(float)
    errors = {}
    for i in range(min_train, len(data)):
        # el precio de D-1 ya se conoce al predecir D, asi que entra en el entrenamiento
        tx, ty = x[max(0, i - window):i], y[max(0, i - window):i]
        mean, std = tx.mean(0), tx.std(0)
        std[std == 0] = 1
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            model = LassoLarsIC(criterion="aic").fit((tx - mean) / std, ty)
        errors[data.index[i]] = abs(y[i] - model.predict(((x[i] - mean) / std)[None, :])[0])
    return pd.Series(errors, dtype=float)


def diebold_mariano(base, full, lags=7):
    """Diferencia media de error (base - full; positiva = full mejora), IC 95 % y p (HAC)."""
    diff = (base - full).dropna()
    if np.allclose(diff, 0):
        return {"gain": 0.0, "low": 0.0, "high": 0.0, "p": 1.0, "n": len(diff)}
    result = sm.OLS(diff.to_numpy(), np.ones(len(diff))).fit(cov_type="HAC", cov_kwds={"maxlags": lags})
    low, high = result.conf_int()[0]
    return {"gain": float(diff.mean()), "low": float(low), "high": float(high),
            "p": float(result.pvalues[0]), "n": len(diff)}
