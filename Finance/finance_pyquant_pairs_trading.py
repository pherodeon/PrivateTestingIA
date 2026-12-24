# %% Install dependencies
# !pip install yfinance statsmodels seaborn matplotlib numpy pandas

# %% Imports and setup
# import numpy as np
import pandas as pd
import yfinance as yf
import matplotlib.pyplot as plt
import seaborn as sns

from statsmodels.tsa.stattools import coint

plt.style.use("seaborn-v0_8")
sns.set_context("talk")

# %% Download market data
tickers_src = [
    "NEE",   # NextEra Energy
    "FSLR",  # First Solar
    "ENPH",  # Enphase Energy
    "PLUG",  # 
    "BEP",   #
    "AQN",
    "PBW",
    "FAN",
    "ICLN",
    # "SEDG",  # SolarEdge
    # "VWS",   # Vestas
    # "ORSTED.CO"  # Ørsted
]

# start = "2021-01-01"
# end = "2024-01-01"
start = "2014-01-01"
end = "2015-01-01"

# prices = (
#     yf.download(tickers_src, start=start, end=end)["Adj Close"]
#     .dropna()
# )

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

prices = get_price_data(tickers_src, start=start, end=end)

tickers = [i for i in tickers_src if i in prices.columns]
tickers_miss = [i for i in tickers_src if i not in prices.columns]


# %% Run cointegration scan
results = []
pairs = []

for i in range(len(tickers)):
    for j in range(i + 1, len(tickers)):
        s1 = prices[tickers[i]]
        s2 = prices[tickers[j]]

        score, pvalue, _ = coint(s1, s2)

        results.append({
            "Asset 1": tickers[i],
            "Asset 2": tickers[j],
            "Score": score,
            "p-value": pvalue
        })

        pairs.append((tickers[i], tickers[j]))

results_df = pd.DataFrame(results)

# %% Filter candidate pairs (loose screen)
candidates = results_df[results_df["p-value"] < 0.10]
candidates = candidates.sort_values("p-value")

print(candidates.head())

# %% Select best pair
best_pair = candidates.iloc[0]
asset_1 = best_pair["Asset 1"]
asset_2 = best_pair["Asset 2"]

print(f"Selected pair: {asset_1} / {asset_2}")
print(f"p-value: {best_pair['p-value']:.4f}")

s1 = prices[asset_1]
s2 = prices[asset_2]

# %% Build spread and z-score
spread = s1 - s2

window = 21
spread_mean = spread.rolling(window, min_periods=window).mean()
spread_std = spread.rolling(window, min_periods=window).std()

zscore = (spread - spread_mean) / spread_std

# %% Heatmap of p-values
pivot = results_df.pivot(
    index="Asset 1",
    columns="Asset 2",
    values="p-value"
)

mask = pivot.isna() | (pivot > 0.10)

plt.figure(figsize=(10, 8))
sns.heatmap(
    pivot,
    mask=mask,
    annot=True,
    fmt=".2f",
    cmap="coolwarm",
    cbar_kws={"label": "p-value"}
)
plt.title("Cointegration p-values (Engle–Granger)")
plt.tight_layout()
plt.show()

# %% Plot spread and z-score
fig, axes = plt.subplots(2, 1, figsize=(14, 10), sharex=True)

axes[0].plot(spread, label="Spread")
axes[0].axhline(0, color="black", linestyle="--")
axes[0].set_title("Spread")

axes[1].plot(zscore, label="Z-score", color="tab:blue")
axes[1].axhline(1, color="red", linestyle="--")
axes[1].axhline(-1, color="red", linestyle="--")
axes[1].axhline(0, color="black", linestyle="--")
axes[1].set_title("Rolling Z-score (21 days)")

plt.suptitle("Pairs Trading: Cointegrated Spread and Signal")
plt.tight_layout()
plt.show()

# %%