
# %% Libraries
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_squared_error
from sklearn.preprocessing import StandardScaler

from statsmodels.tsa.ar_model import AutoReg
from statsmodels.tsa.statespace.sarimax import SARIMAX

import tensorflow as tf
from tensorflow.keras import layers, models

# %% 1. Preparación de datos

def prepare_series(df: pd.DataFrame) -> pd.Series:
    s = df["price"].dropna().copy()
    s = s.asfreq("B").ffill()
    return s

# %% 2. Dataset supervisado (lags)
def make_lagged_matrix(series: pd.Series, lags: int) -> tuple:
    X, y = [], []
    values = series.values
    for i in range(lags, len(values)):
        X.append(values[i - lags:i])
        y.append(values[i])
    return np.array(X), np.array(y)

# %% 3. Regresion lineal
def linear_regression_model(series: pd.Series, lags: int = 5) -> float:
    X, y = make_lagged_matrix(series, lags)
    split = int(len(X) * 0.8)

    model = LinearRegression()
    model.fit(X[:split], y[:split])

    y_pred = model.predict(X[split:])
    return mean_squared_error(y[split:], y_pred)

# %% 4. Modelo autoregresivo (AR)
def autoreg_model(series: pd.Series, lags: int = 5) -> float:
    split = int(len(series) * 0.8)
    train, test = series[:split], series[split:]

    model = AutoReg(train, lags=lags).fit()
    preds = model.predict(start=test.index[0], end=test.index[-1])

    return mean_squared_error(test, preds)

# %% 5. SARIMAX
def sarimax_model(series: pd.Series) -> float:
    split = int(len(series) * 0.8)
    train, test = series[:split], series[split:]

    model = SARIMAX(
        train,
        order=(1, 1, 1),
        seasonal_order=(1, 1, 1, 5),
        enforce_stationarity=False,
        enforce_invertibility=False,
    ).fit(disp=False)

    forecast = model.forecast(len(test))
    return mean_squared_error(test, forecast)

# %% 6. LSTM
def lstm_model(series: pd.Series, lags: int = 20) -> float:
    X, y = make_lagged_matrix(series, lags)
    split = int(len(X) * 0.8)

    scaler = StandardScaler()
    X = scaler.fit_transform(X)

    X = X.reshape(X.shape[0], X.shape[1], 1)

    model = models.Sequential([
        layers.LSTM(50, activation="tanh"),
        layers.Dense(1)
    ])
    model.compile(optimizer="adam", loss="mse")

    model.fit(
        X[:split], y[:split],
        epochs=10,
        batch_size=32,
        verbose=0
    )

    preds = model.predict(X[split:], verbose=0).flatten()
    return mean_squared_error(y[split:], preds)

# %% 7. Transfomer sencillo 
def transformer_model(series: pd.Series, lags: int = 20) -> float:
    X, y = make_lagged_matrix(series, lags)
    split = int(len(X) * 0.8)

    X = X.reshape(X.shape[0], X.shape[1], 1)

    inputs = layers.Input(shape=(lags, 1))
    x = layers.LayerNormalization()(inputs)
    x = layers.MultiHeadAttention(num_heads=2, key_dim=16)(x, x)
    x = layers.GlobalAveragePooling1D()(x)
    outputs = layers.Dense(1)(x)

    model = models.Model(inputs, outputs)
    model.compile(optimizer="adam", loss="mse")

    model.fit(
        X[:split], y[:split],
        epochs=10,
        batch_size=32,
        verbose=0
    )

    preds = model.predict(X[split:], verbose=0).flatten()
    return mean_squared_error(y[split:], preds)

# %% 8. Comparación de modelos
def compare_models(df: pd.DataFrame) -> pd.DataFrame:
    series = prepare_series(df)

    results = {
        "Linear Regression": linear_regression_model(series),
        "AutoReg": autoreg_model(series),
        "SARIMAX": sarimax_model(series),
        "LSTM": lstm_model(series),
        "Transformer": transformer_model(series),
    }

    return pd.DataFrame.from_dict(
        results, orient="index", columns=["MSE"]
    ).sort_values("MSE")

# %% 9.
def sell_signal(predicted_price: float, last_price: float, threshold: float = -0.01) -> bool:
    expected_return = (predicted_price - last_price) / last_price
    return expected_return < threshold

# %%


# %% uso del modelo
results = compare_models(df)
print(results)
