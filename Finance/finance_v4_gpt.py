# %%
# REQUIREMENTS & IMPORTS
# If you don't have these packages installed, uncomment the pip line below and run.
# !pip install yfinance numpy pandas matplotlib seaborn scipy scikit-learn PyPortfolioOpt

import numpy as np
import pandas as pd
import yfinance as yf
import matplotlib.pyplot as plt
import seaborn as sns
from scipy.stats import norm
from scipy.cluster.hierarchy import linkage
from sklearn.covariance import LedoitWolf
from pypfopt import expected_returns, risk_models, EfficientFrontier, HRPOpt

plt.style.use("seaborn-v0_8")
TRADING_DAYS = 252
np.random.seed(42)

# %%
# PARAMETERS & DATA DOWNLOAD
tickers = ["AAPL", "MSFT", "GOOGL", "TSLA", "AMZN"]   # modify as needed
benchmark = ["SPY"]
start_date = "2018-01-01"
end_date = None

# def get_prices(tickers, start=start_date, end=end_date):
#     df = yf.download(tickers, start=start, end=end, progress=False)["Adj Close"]
#     if isinstance(df, pd.Series):
#         df = df.to_frame()
#     return df.dropna(how='all')

# def get_price_data(tickers, start="2015-01-01", end=None):
#     df = yf.download(tickers, start=start, end=end, progress=False)["Adj Close"]
#     if isinstance(df, pd.Series):
#         df = df.to_frame()
#     return df

def get_prices(tickers, start="2015-01-01", end=None):
    """
    Download historical adjusted close prices for tickers.
    Returns DataFrame with adjusted close prices.
    """
    
    if end is None:
        from datetime import datetime
        end=datetime.today().strftime('%Y-%m-%d')
        
    price = yf.download(tickers, start=start, end=end, progress=False, threads=True, group_by='ticker')
    # Normalize to multi-index handling: if multiple tickers, columns will be like ('AAPL','Adj Close')
    if isinstance(price.columns, pd.MultiIndex):
        if ('Adj Close' in price.columns.levels[1]):
            adj = price.loc[:, (slice(None), "Adj Close")]
            adj.columns = adj.columns.droplevel(1)
            adj = adj.sort_index(axis=1)
            return adj
        else:
            # fallback: try 'Close'
            close = price.loc[:, (slice(None), "Close")]
            close.columns = close.columns.droplevel(1)
            close = close.sort_index(axis=1)
            return close
    else:
        # single ticker data
        if 'Adj Close' in price.columns:
            return price['Adj Close'].to_frame()
        else:
            return price['Close'].to_frame()



prices = get_prices(tickers + benchmark, start=start_date)
# Keep only tickers with data
available_assets = [t for t in tickers if t in prices.columns]
prices = prices[available_assets + [b for b in benchmark if b in prices.columns]]
prices = prices.dropna(axis=0, how='any')  # for simplicity in backtests
returns = prices[available_assets].pct_change().dropna()
returns_bench = prices[benchmark].pct_change().dropna()

# quick sanity
print("Assets used:", available_assets)
print("Data range:", prices.index.min(), "to", prices.index.max())

# %%
# ESTIMATE MEAN & COVARIANCE (shrinkage for stability)
mu = returns.mean()                        # daily mean
lw = LedoitWolf().fit(returns.values)
cov = pd.DataFrame(lw.covariance_, index=returns.columns, columns=returns.columns)

# Annualized convenience
def annualize_return(daily_r):
    return (1 + daily_r) ** TRADING_DAYS - 1

# %%
# PORTFOLIO CONSTRUCTION (Tangency & HRP)
rf_rate = 0.02

# Markowitz tangency (max Sharpe)
mu_ann = expected_returns.mean_historical_return(prices[available_assets])  # annual expected
S = risk_models.CovarianceShrinkage(prices[available_assets]).ledoit_wolf()  # annual covariance
ef = EfficientFrontier(mu_ann, S)
w_tang = ef.max_sharpe(rf=rf_rate)
w_tang = ef.clean_weights()
w_tang_series = pd.Series(w_tang).reindex(available_assets).fillna(0)

# HRP portfolio
hrp = HRPOpt(returns)  # HRPOpt expects returns (daily)
w_hrp = hrp.optimize()  # returns dict
w_hrp_series = pd.Series(w_hrp).reindex(available_assets).fillna(0)

print("\nTangency weights:\n", w_tang_series)
print("\nHRP weights:\n", w_hrp_series)

# %%
# HELPER: portfolio performance point (annualized return & vol)
def portfolio_perf_from_daily(weights, daily_mean, daily_cov):
    w = np.asarray(weights)
    ann_ret = np.dot(daily_mean, w) * TRADING_DAYS
    ann_vol = np.sqrt(np.dot(w.T, np.dot(daily_cov * TRADING_DAYS, w)))
    return ann_ret, ann_vol

# compute current perf
tang_ret, tang_vol = portfolio_perf_from_daily(w_tang_series.values, mu.values, cov.values)
hrp_ret, hrp_vol = portfolio_perf_from_daily(w_hrp_series.values, mu.values, cov.values)
print(f"\nTangency ann return {tang_ret:.3%}, ann vol {tang_vol:.3%}")
print(f"HRP ann return {hrp_ret:.3%}, ann vol {hrp_vol:.3%}")

# %%
# MONTE-CARLO VaR & ES
def monte_carlo_var_es(weights, mu_daily, cov_daily, days=1, n_sims=100000, alpha_list=(0.95, 0.99)):
    """
    Simulate portfolio returns for 'days' horizon using multivariate normal
    (mu_daily, cov_daily). Returns VaR and ES for each alpha in alpha_list.
    weights: array-like aligned with mu_daily index
    days: holding period in trading days (int)
    n_sims: number of Monte Carlo sims
    alpha_list: tuple of confidence levels (e.g., 0.95 for 95% VaR)
    """
    w = np.asarray(weights)
    # For multi-day horizon, use mean*days and cov*days (assuming iid daily returns)
    mu_h = mu_daily * days
    cov_h = cov_daily * days
    # Cholesky or eigen decomposition for sampling stability
    try:
        L = np.linalg.cholesky(cov_h)
        z = np.random.normal(size=(n_sims, len(mu_h)))
        sims = z.dot(L.T) + mu_h  # shape (n_sims, n_assets)
    except np.linalg.LinAlgError:
        # fallback to multivariate_normal from numpy (slower)
        sims = np.random.multivariate_normal(mu_h, cov_h, size=n_sims)
    # portfolio returns across sims
    port_rets = sims.dot(w)
    # losses defined as negative returns
    losses = -port_rets
    res = {}
    for alpha in alpha_list:
        q = np.quantile(losses, alpha)
        es = losses[losses >= q].mean()
        res[f"VaR_{int(alpha*100)}"] = q
        res[f"ES_{int(alpha*100)}"] = es
    # also provide distribution summary
    res['sim_mean'] = port_rets.mean()
    res['sim_std'] = port_rets.std()
    return res, port_rets

# Example quick run (1-day VaR)
print("\nRunning Monte Carlo VaR (this may take a moment)...")
mc_res_tang, mc_sims_tang = monte_carlo_var_es(w_tang_series.values, mu.values, cov.values, days=1, n_sims=50000)
mc_res_hrp, mc_sims_hrp = monte_carlo_var_es(w_hrp_series.values, mu.values, cov.values, days=1, n_sims=50000)

print("\nTangency MC VaR/ES (1-day):", mc_res_tang)
print("HRP MC VaR/ES (1-day):", mc_res_hrp)

# %%
# PLOT simulated distribution for a portfolio
def plot_simulated_pnl(port_rets, title="Simulated portfolio returns (horizon)"):
    plt.figure(figsize=(10,5))
    sns.histplot(port_rets, bins=200, stat='density', kde=True)
    plt.xlabel("Simulated portfolio return")
    plt.title(title)
    plt.grid(True)
    plt.show()

plot_simulated_pnl(mc_sims_tang, title="Tangency: Monte Carlo Simulated 1-day Returns")
plot_simulated_pnl(mc_sims_hrp, title="HRP: Monte Carlo Simulated 1-day Returns")

# %%
# STRESS TESTING FRAMEWORK
def stress_scenarios(mu_daily, cov_daily):
    """
    Return a dict of scenario adjustments:
      - 'market_crash_20pct': shift all asset means down by 20% (one-off shock)
      - 'equity_crash_40pct': shift means by -40%
      - 'vol_spike_x2': multiply covariance by 2
      - 'combined': (-25% mean, cov*1.8)
      - 'single_asset_shock': large negative shock in the first asset (index 0)
    Note: mean shifts are applied as absolute returns (daily), here implemented as subtracting fraction from mean.
    """
    scenarios = {}
    # We interpret "-20%" as a one-day negative return of -0.20 applied to expected return vector
    scenarios['market_crash_-20%'] = {'mu_shift': np.full_like(mu_daily, -0.20), 'cov_scale': 1.0}
    scenarios['market_crash_-40%'] = {'mu_shift': np.full_like(mu_daily, -0.40), 'cov_scale': 1.0}
    scenarios['vol_spike_x2'] = {'mu_shift': np.zeros_like(mu_daily), 'cov_scale': 2.0}
    scenarios['combined_-25%_vol1.8'] = {'mu_shift': np.full_like(mu_daily, -0.25), 'cov_scale': 1.8}
    # single asset shock on the weakest diversification asset (index 0 here)
    s = np.zeros_like(mu_daily)
    s[0] = -0.5  # -50% one-day shock to asset 0
    scenarios['single_asset_shock_-50%_asset0'] = {'mu_shift': s, 'cov_scale': 1.0}
    return scenarios

def run_stress_test(weights, mu_daily, cov_daily, scenario_def, days=1, n_sims=50000, alpha_list=(0.95,0.99)):
    mu_shift = scenario_def.get('mu_shift', np.zeros_like(mu_daily))
    cov_scale = scenario_def.get('cov_scale', 1.0)
    mu_s = mu_daily + mu_shift  # apply shock
    cov_s = cov_daily * cov_scale
    res, sims = monte_carlo_var_es(weights, mu_s, cov_s, days=days, n_sims=n_sims, alpha_list=alpha_list)
    return res, sims

scenarios = stress_scenarios(mu.values, cov.values)
# Run a few scenario tests for tangency portfolio (1-day horizon)
print("\nStress test examples (1-day):")
for name, defn in scenarios.items():
    r, sims = run_stress_test(w_tang_series.values, mu.values, cov.values, defn, days=1, n_sims=20000)
    print(f"Scenario {name}: VaR95={r['VaR_95']:.2%}, ES95={r['ES_95']:.2%}, mean={r['sim_mean']:.4%}")

# %%
# PLOTTING STRESS IMPACTS SUMMARY (VaR95 across scenarios)
def stress_summary_table(weights, mu_daily, cov_daily, scenarios_dict, days=1, n_sims=20000):
    rows = []
    for name, defn in scenarios_dict.items():
        r, sims = run_stress_test(weights, mu_daily, cov_daily, defn, days=days, n_sims=n_sims)
        rows.append({
            'scenario': name,
            'VaR95': r['VaR_95'],
            'ES95': r['ES_95'],
            'sim_mean': r['sim_mean'],
            'sim_std': r['sim_std']
        })
    return pd.DataFrame(rows).set_index('scenario')

summary_tang = stress_summary_table(w_tang_series.values, mu.values, cov.values, scenarios, days=1, n_sims=20000)
summary_hrp = stress_summary_table(w_hrp_series.values, mu.values, cov.values, scenarios, days=1, n_sims=20000)

print("\nTangency stress summary (1-day):\n", summary_tang)
print("\nHRP stress summary (1-day):\n", summary_hrp)

# A bar chart comparing VaR95 by scenario
plt.figure(figsize=(10,5))
df_plot = pd.concat([summary_tang['VaR95'], summary_hrp['VaR95']], axis=1)
df_plot.columns = ['Tangency VaR95', 'HRP VaR95']
df_plot.plot.barh()
plt.title("VaR95 under stress scenarios (more negative = larger loss)")
plt.xlabel("VaR95 (loss, decimal)")
plt.grid(True)
plt.show()

# %%
# BACKTEST WITH TRANSACTION COSTS & REBALANCING
def backtest_with_rebalancing(prices_df, init_weights, rebalance_freq='M', tc_per_unit=0.001, cash_rate=0.0):
    """
    Backtest a portfolio with periodic rebalancing and transaction costs.
    - prices_df: DataFrame of prices for assets (columns match weight index)
    - init_weights: pd.Series or dict initial target weights
    - rebalance_freq: pandas offset alias for resampling rebalancing dates (e.g., 'M' monthly, 'Q' quarterly)
    - tc_per_unit: transaction cost per unit traded as proportion of traded value (e.g., 0.001 = 10 bps)
    - cash_rate: daily risk-free rate for cash holdings (ignored if fully invested)
    Returns DataFrame: portfolio value, daily returns, turnover history, cost history
    """
    assets = list(init_weights.index)
    px = prices_df[assets].copy()
    # align dates and drop NaNs
    px = px.dropna(how='any')
    dates = px.index
    # initial portfolio: start with $1.0 NAV fully invested according to init_weights
    nav = 1.0
    weights = init_weights.reindex(assets).fillna(0).astype(float)
    holdings = (weights * nav) / px.iloc[0]  # number of shares
    nav_hist = []
    turnover_hist = []
    tc_hist = []
    weights_hist = []
    # compute rebalancing dates (use period end)
    rebal_dates = px.resample(rebalance_freq).last().index
    # ensure first date is included
    if dates[0] not in rebal_dates:
        rebal_dates = rebal_dates.insert(0, dates[0])
    current_weights = weights.copy()
    last_weights = current_weights.copy()
    for today in dates:
        # compute daily NAV from holdings mark-to-market
        px_today = px.loc[today]
        nav = (holdings * px_today).sum()
        nav_hist.append(nav)
        weights_today = (holdings * px_today) / nav
        weights_hist.append(weights_today.values)
        # rebalancing at end of day if today is in rebal_dates (except first date)
        if today in rebal_dates and today != dates[0]:
            target_weights = init_weights.reindex(assets).fillna(0).astype(float)
            # compute desired holdings in number of shares
            desired_holdings = (target_weights * nav) / px_today
            # turnover = sum absolute value of change in weights (percentage of NAV)
            traded_value = np.abs(desired_holdings - holdings) * px_today
            turnover = traded_value.sum() / nav  # fraction of NAV traded
            cost = traded_value.sum() * tc_per_unit  # absolute cost subtracted from NAV
            # subtract cost from nav and update holdings accordingly (assuming cost taken from cash / sold assets)
            nav_after_cost = nav - cost
            # recompute holdings to match new nav_after_cost proportionally to target weights
            holdings = (target_weights * nav_after_cost) / px_today
            # record turnover and cost
            turnover_hist.append((today, turnover))
            tc_hist.append((today, cost))
            last_weights = target_weights.copy()
        # otherwise, continue without rebalance
    # build results DataFrame
    nav_series = pd.Series(nav_hist, index=dates, name='NAV')
    daily_returns = nav_series.pct_change().fillna(0)
    turnover_df = pd.DataFrame(turnover_hist, columns=['date', 'turnover']).set_index('date') if turnover_hist else pd.DataFrame(columns=['turnover'])
    tc_df = pd.DataFrame(tc_hist, columns=['date', 'cost']).set_index('date') if tc_hist else pd.DataFrame(columns=['cost'])
    weights_df = pd.DataFrame(weights_hist, index=dates, columns=assets)
    return {'nav': nav_series, 'returns': daily_returns, 'turnover': turnover_df, 'costs': tc_df, 'weights': weights_df}

# NOTE: The above function uses constant target weights; to backtest strategy that recomputes weights each rebalance period,
# you can adapt the function to accept a weights_by_date function that returns target weights for a given date.

# Example: backtest Markowitz (tangency) & HRP with monthly rebalancing and 10 bps cost
tc = 0.001  # 10 bps per trade (0.1%) - adjust to your TCA
# create initial weight series for both (they are static here)
init_weights_tang = w_tang_series
init_weights_hrp = w_hrp_series

bt_tang = backtest_with_rebalancing(prices[available_assets], init_weights_tang, rebalance_freq='M', tc_per_unit=tc)
bt_hrp = backtest_with_rebalancing(prices[available_assets], init_weights_hrp, rebalance_freq='M', tc_per_unit=tc)

# Plot NAVs
plt.figure(figsize=(12,6))
plt.plot(bt_tang['nav'], label='Tangency (tc=10bps, monthly rebalance)')
plt.plot(bt_hrp['nav'], label='HRP (tc=10bps, monthly rebalance)')
# add SPY cumulative as benchmark
if 'SPY' in prices.columns:
    spy_cum = (1 + returns_bench['SPY']).cumprod()
    plt.plot(spy_cum * bt_tang['nav'].iloc[0], linestyle='--', label='SPY (benchmark)')
plt.title("Backtest: NAV with Transaction Costs & Monthly Rebalance")
plt.legend()
plt.grid(True)
plt.show()

# Summary metrics from backtests
def backtest_summary(bt):
    ann_return = bt['returns'].mean() * TRADING_DAYS
    ann_vol = bt['returns'].std() * np.sqrt(TRADING_DAYS)
    sharpe = (ann_return - rf_rate) / ann_vol if ann_vol != 0 else np.nan
    cumulative = bt['nav'].iloc[-1] / bt['nav'].iloc[0] - 1
    max_dd = ((bt['nav'] / bt['nav'].cummax()) - 1).min()
    total_cost = bt['costs']['cost'].sum() if not bt['costs'].empty else 0.0
    total_turnover = bt['turnover']['turnover'].sum() if not bt['turnover'].empty else 0.0
    return pd.Series({
        'Ann Return': ann_return,
        'Ann Vol': ann_vol,
        'Sharpe': sharpe,
        'Cumulative Return': cumulative,
        'Max Drawdown': max_dd,
        'Total Costs (abs)': total_cost,
        'Total Turnover (fraction)': total_turnover
    })

summary_tang_bt = backtest_summary(bt_tang)
summary_hrp_bt = backtest_summary(bt_hrp)
summary = pd.DataFrame({'Tangency': summary_tang_bt, 'HRP': summary_hrp_bt})
print("\nBacktest summary (with transaction costs):\n", summary.T)

# %%
# TURNOVER & COSTS TIMELINES
plt.figure(figsize=(12,5))
if not bt_tang['turnover'].empty:
    plt.plot(bt_tang['turnover']['turnover'].cumsum(), label='Tangency cumulative turnover')
if not bt_hrp['turnover'].empty:
    plt.plot(bt_hrp['turnover']['turnover'].cumsum(), label='HRP cumulative turnover')
plt.title('Cumulative Turnover over time')
plt.legend()
plt.grid(True)
plt.show()

plt.figure(figsize=(12,5))
if not bt_tang['costs'].empty:
    plt.plot(bt_tang['costs']['cost'].cumsum(), label='Tangency cumulative costs')
if not bt_hrp['costs'].empty:
    plt.plot(bt_hrp['costs']['cost'].cumsum(), label='HRP cumulative costs')
plt.title('Cumulative Transaction Costs')
plt.legend()
plt.grid(True)
plt.show()

# %% OPTIONAL: backtest with strategy-driven weights at each rebalance
# Example: recompute Markowitz weights every month using trailing 252 trading days (1 year) of returns
def dynamic_backtest(prices_df, weights_func, lookback_days=252, rebalance_freq='M', tc_per_unit=0.001):
    """
    weights_func(prices_window) -> pd.Series weights aligned to assets
    recompute target weights at each rebalance using the trailing window and apply transaction costs
    """
    assets = prices_df.columns.tolist()
    px = prices_df.dropna(how='any')
    dates = px.index
    nav = 1.0
    holdings = None
    nav_hist = []
    turnover_hist = []
    costs_hist = []
    weights_hist = []
    rebal_dates = px.resample(rebalance_freq).last().index
    if dates[0] not in rebal_dates:
        rebal_dates = rebal_dates.insert(0, dates[0])
    for today in dates:
        # establish holdings on first day
        if holdings is None:
            # compute initial weights using available lookback window (or use entire history if not enough)
            start_look = max(px.index[0], today - pd.Timedelta(days=lookback_days*1.1))
            window = px.loc[start_look:today].iloc[:-1] if len(px.loc[start_look:today])>1 else px.loc[start_look:today]
            target_weights = weights_func(window)
            target_weights = target_weights.reindex(assets).fillna(0).astype(float)
            holdings = (target_weights * nav) / px.loc[today]
            last_target = target_weights
        # mark to market
        nav = (holdings * px.loc[today]).sum()
        nav_hist.append(nav)
        weights_hist.append(((holdings * px.loc[today]) / nav).values)
        # rebalance on rebal_dates
        if today in rebal_dates and today != dates[0]:
            # compute target weights using trailing lookback window
            start_look = today - pd.Timedelta(days=lookback_days)
            window = px.loc[start_look:today].iloc[:-1] if len(px.loc[start_look:today])>1 else px.loc[start_look:today]
            target_weights = weights_func(window)
            target_weights = target_weights.reindex(assets).fillna(0).astype(float)
            desired_holdings = (target_weights * nav) / px.loc[today]
            traded_value = np.abs(desired_holdings - holdings) * px.loc[today]
            turnover = traded_value.sum() / nav
            cost = traded_value.sum() * tc_per_unit
            # apply cost and adjust holdings to new NAV
            nav_after_cost = nav - cost
            holdings = (target_weights * nav_after_cost) / px.loc[today]
            turnover_hist.append((today, turnover))
            costs_hist.append((today, cost))
            last_target = target_weights
    nav_series = pd.Series(nav_hist, index=dates, name='NAV')
    returns_series = nav_series.pct_change().fillna(0)
    turnover_df = pd.DataFrame(turnover_hist, columns=['date','turnover']).set_index('date') if turnover_hist else pd.DataFrame(columns=['turnover'])
    costs_df = pd.DataFrame(costs_hist, columns=['date','cost']).set_index('date') if costs_hist else pd.DataFrame(columns=['cost'])
    weights_df = pd.DataFrame(weights_hist, index=dates, columns=assets)
    return {'nav': nav_series, 'returns': returns_series, 'turnover': turnover_df, 'costs': costs_df, 'weights': weights_df}

# Example: dynamic rebalancing Markowitz (compute tangency weights monthly using last year of data)
def markowitz_weights_from_window(prices_window):
    # compute expected returns & cov from the window and return tangency weights (no short)
    # if window too small, fall back to equal weights
    if len(prices_window) < 20:
        return pd.Series(1/len(available_assets), index=available_assets)
    rets = prices_window.pct_change().dropna()
    mu_w = rets.mean() * TRADING_DAYS
    S_w = pd.DataFrame(LedoitWolf().fit(rets.values).covariance_, index=rets.columns, columns=rets.columns) * TRADING_DAYS
    ef = EfficientFrontier(mu_w, S_w)
    try:
        w = ef.max_sharpe(rf=rf_rate)
    except Exception:
        w = ef.max_sharpe(rf=rf_rate)  # try again; if fails, fall back
    w = ef.clean_weights()
    return pd.Series(w).reindex(available_assets).fillna(0).astype(float)

print("\nRunning dynamic backtest (Markowitz monthly rebalancing using trailing 252 days) ...")
dyn_bt_markowitz = dynamic_backtest(prices[available_assets], markowitz_weights_from_window, lookback_days=252, rebalance_freq='M', tc_per_unit=tc)

plt.figure(figsize=(12,6))
plt.plot(dyn_bt_markowitz['nav'], label='Dynamic Markowitz (monthly)')
plt.plot(bt_tang['nav'], label='Static Tangency (monthly rebalance static weights)')
if 'SPY' in prices.columns:
    plt.plot(spy_cum * dyn_bt_markowitz['nav'].iloc[0], linestyle='--', label='SPY benchmark')
plt.legend()
plt.title('Dynamic Markowitz vs Static Tangency (tc applied)')
plt.grid(True)
plt.show()

# Summary dynamic
print("\nDynamic Markowitz backtest summary:\n", backtest_summary(dyn_bt_markowitz))

# %%
# FINAL SUMMARY TABLE (VaR, Stress & Backtest)
summary_table = pd.DataFrame({
    'Tangency_MC_VaR95_1d': [mc_res_tang['VaR_95']],
    'Tangency_MC_ES95_1d': [mc_res_tang['ES_95']],
    'HRP_MC_VaR95_1d': [mc_res_hrp['VaR_95']],
    'HRP_MC_ES95_1d': [mc_res_hrp['ES_95']],
}).T
summary_table.columns = ['value']
print("\nQuick summary (Monte Carlo 1-day VaR/ES):\n", summary_table)

print("\nBacktest summaries (static monthly rebalance with tc):")
print(summary.T)

# You can save results if needed:
# summary.to_csv("backtest_summary.csv")
# summary_tang.to_csv("tangency_stress_summary.csv")
# summary_hrp.to_csv("hrp_stress_summary.csv")

# %%
# NOTES & NEXT STEPS
print("""
Notes:
- Monte Carlo uses a multivariate-normal model of returns. For heavy tails use Student-t or bootstrap historical blocks.
- Stress scenarios here are simple: large negative mean shifts (one-day shocks) or covariance scaling. You can design scenarios:
    * sector collapse (shock only a subset of assets),
    * correlation breakdown (increase off-diagonal correlations),
    * liquidity shock (simulate large temporary bid-ask spread as additional transaction cost).
- Transaction costs here are proportional to traded value (a simple but common assumption). You can refine with:
    * fixed costs per trade, minimum trade size, or variable slippage tied to turnover,
    * market impact models (cost ∝ turnover^gamma).
- Dynamic backtest recomputes weights at each rebalance using trailing window; you can add look-ahead avoidance by using data that would have been available in real-time.
- Adjust n_sims (Monte Carlo) to trade speed vs accuracy. 50k sims is often a good starting point.

If you want, I can:
- replace the MV normal MC with a Student-t or bootstrap block-resampling MC,
- add sector-specific stress scenarios or correlation-breakdown shocks,
- include turnover constraints and minimum trade sizes,
- produce a downloadable notebook (.ipynb) or a compact report (PDF).
""")

#%%