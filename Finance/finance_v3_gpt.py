# %% INSTALL & IMPORTS
# !pip install yfinance pandas numpy plotly scipy PyPortfolioOpt

import pandas as pd
import numpy as np
import yfinance as yf
import plotly.graph_objects as go
import plotly.express as px

from scipy.stats import skew, kurtosis
from pypfopt import EfficientFrontier, risk_models, expected_returns, HRPOpt

TRADING_DAYS = 252


# %% DOWNLOAD PRICE DATA
def get_price_data(tickers, start="2015-01-01", end=None):
    """
    Download historical adjusted close prices for tickers.
    Returns DataFrame with adjusted close prices.
    """
    if end is None:
        from datetime import datetime
        end = datetime.today().strftime("%Y-%m-%d")

    price = yf.download(
        tickers,
        start=start,
        end=end,
        progress=False,
        threads=True,
        group_by="ticker",
    )

    if isinstance(price.columns, pd.MultiIndex):
        if ("Adj Close" in price.columns.levels[1]):
            adj = price.loc[:, (slice(None), "Adj Close")]
            adj.columns = adj.columns.droplevel(1)
            return adj.sort_index(axis=1)
        else:
            close = price.loc[:, (slice(None), "Close")]
            close.columns = close.columns.droplevel(1)
            return close.sort_index(axis=1)
    else:
        col = "Adj Close" if "Adj Close" in price.columns else "Close"
        return price[col].to_frame()


tickers = ["AAPL", "MSFT", "GOOGL", "TSLA", "AMZN", "NVDA", "AMD"]
benchmark = ["SPY"]

# Tesla IPO (29/Jun/2010, Testa viable Q1-3 2013)
prices = get_price_data(tickers, start="2010-01-01")
bench = get_price_data(benchmark, start="2010-01-01")

returns = prices.pct_change().dropna()
returns_bench = bench.pct_change().dropna()


# %% PERFORMANCE METRICS
def compute_metrics(prices, rf=0.02):
    r = prices.pct_change().dropna()

    ann_return = (1 + r.mean()) ** TRADING_DAYS - 1
    ann_vol = r.std() * np.sqrt(TRADING_DAYS)

    sharpe = (ann_return - rf) / ann_vol
    sortino = (ann_return - rf) / (r[r < 0].std() * np.sqrt(TRADING_DAYS))

    cum = (1 + r).cumprod()
    peak = cum.cummax()
    dd = (cum - peak) / peak
    max_dd = dd.min()

    metrics = pd.DataFrame({
        "Annual Return": ann_return,
        "Annual Vol": ann_vol,
        "Sharpe": sharpe,
        "Sortino": sortino,
        "Calmar": ann_return / abs(max_dd),
        "Max Drawdown": max_dd,
        "Omega": r[r > 0].sum() / abs(r[r < 0].sum()),
        "Skew": r.skew(),
        "Kurtosis": r.kurtosis(),
        "VaR 95%": r.quantile(0.05),
        "VaR 99%": r.quantile(0.01),
        "ES 95%": r[r <= r.quantile(0.05)].mean(),
        "ES 99%": r[r <= r.quantile(0.01)].mean(),
    })

    return metrics


metrics = compute_metrics(prices)
metrics

# %% Prices plot

fig = go.Figure()

for col in prices.columns:
    fig.add_trace(go.Scatter(x=prices.index, y=prices[col], name=col))

# fig.add_trace(
#     go.Scatter(
#         x=cum_bench.index,
#         y=cum_bench.iloc[:, 0],
#         name="SPY",
#         line=dict(dash="dash", width=3),
#     )
# )

fig.update_layout(
    title="Prices",  # vs Benchmark (SPY)
    xaxis_title="Date",
    yaxis_title="Prices",
    template="plotly_white",
)

fig.show()


# %% CUMULATIVE RETURNS VS BENCHMARK (PLOTLY)
cum = (1 + returns).cumprod()
cum_bench = (1 + returns_bench).cumprod()

fig = go.Figure()

for col in cum.columns:
    fig.add_trace(go.Scatter(x=cum.index, y=cum[col], name=col))

fig.add_trace(
    go.Scatter(
        x=cum_bench.index,
        y=cum_bench.iloc[:, 0],
        name="SPY",
        line=dict(dash="dash", width=3),
    )
)

fig.update_layout(
    title="Cumulative Returns vs Benchmark (SPY)",
    xaxis_title="Date",
    yaxis_title="Growth of $1",
    template="plotly_white",
)

fig.show()


# %% ROLLING VOLATILITY (PLOTLY)
rolling_vol = returns.rolling(30).std() * np.sqrt(TRADING_DAYS)

fig = px.line(
    rolling_vol,
    title="Rolling 30-Day Annualized Volatility",
    template="plotly_white",
)

fig.update_layout(
    xaxis_title="Date",
    yaxis_title="Volatility",
)

fig.show()


# %% ROLLING SHARPE RATIO (PLOTLY)
rolling_sharpe = (
    returns.rolling(30).mean() * TRADING_DAYS
) / (
    returns.rolling(30).std() * np.sqrt(TRADING_DAYS)
)

fig = px.line(
    rolling_sharpe,
    title="Rolling Sharpe Ratio (30 days)",
    template="plotly_white",
)

fig.update_layout(
    xaxis_title="Date",
    yaxis_title="Sharpe Ratio",
)

fig.show()


# %% DRAWDOWNS (PLOTLY)
cum = (1 + returns).cumprod()
peak = cum.cummax()
dd = (cum - peak) / peak

fig = px.line(
    dd,
    title="Drawdowns",
    template="plotly_white",
)

fig.update_layout(
    xaxis_title="Date",
    yaxis_title="Drawdown",
)

fig.show()


# %% CORRELATION HEATMAP (PLOTLY)
corr = returns.corr()

fig = px.imshow(
    corr,
    text_auto=".2f",
    color_continuous_scale="RdBu",
    title="Return Correlation Matrix",
)

fig.update_layout(template="plotly_white")
fig.show()


# %% MARKOWITZ PORTFOLIO OPTIMIZATION
mu = expected_returns.mean_historical_return(prices)
S = risk_models.sample_cov(prices)

ef = EfficientFrontier(mu, S)
weights_markowitz = ef.max_sharpe()
weights_markowitz_df = pd.DataFrame.from_dict(
    ef.clean_weights(), orient="index", columns=["Weight"]
)

weights_markowitz_df


# %% HRP – HIERARCHICAL RISK PARITY
hrp = HRPOpt(returns)
weights_hrp = hrp.optimize()

weights_hrp_df = pd.DataFrame.from_dict(
    weights_hrp, orient="index", columns=["Weight"]
)

weights_hrp_df


# %% PORTFOLIO COMPARISON VS BENCHMARK (PLOTLY)
def portfolio_returns(weights, returns):
    w = np.array(list(weights.values()))
    return (returns * w).sum(axis=1)


portfolio_markowitz = portfolio_returns(weights_markowitz, returns)
portfolio_hrp = portfolio_returns(weights_hrp, returns)

cum_m = (1 + portfolio_markowitz).cumprod()
cum_h = (1 + portfolio_hrp).cumprod()

fig = go.Figure()

fig.add_trace(go.Scatter(x=cum_m.index, y=cum_m, name="Markowitz"))
fig.add_trace(go.Scatter(x=cum_h.index, y=cum_h, name="HRP"))
fig.add_trace(
    go.Scatter(
        x=cum_bench.index,
        y=cum_bench.iloc[:, 0],
        name="SPY",
        line=dict(dash="dash", width=3),
    )
)

fig.update_layout(
    title="Portfolio Performance vs SPY Benchmark",
    xaxis_title="Date",
    yaxis_title="Growth of $1",
    template="plotly_white",
)

fig.show()

# %% Next enhancements available
# 
# If you want, I can extend this with:
# 
# 🔹 Monte-Carlo VaR & portfolio stress testing
# 🔹 Efficient frontier chart
# 🔹 Black-Litterman optimization
# 🔹 Automatic PDF report generation
# 🔹 Factor models (Fama-French, PCA Risk, etc.)
# 🔹 Backtest transaction costs & rebalancing frequency
