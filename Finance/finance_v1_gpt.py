# %%
#!/usr/bin/env python3
"""
financial_metrics.py

Downloads price and basic fundamental data for a selection of tickers using yfinance,
computes important financial metrics and ratios, including the (annualized) Sharpe ratio.

Requirements:
    pip install yfinance pandas numpy scipy

Usage:
    python financial_metrics.py
    Or:
    python financial_metrics.py --tickers AAPL MSFT GOOGL --start 2020-01-01 --end 2025-12-01 --save results.csv

Notes:
 - Fundamental metrics rely on what yfinance exposes (info, financials, balance_sheet, cashflow).
 - Ratios attempt to use trailing annual or most-recent values; missing data will result in NaN.
 - Sharpe ratio is computed using daily returns and annualized (252 trading days). Default risk-free rate is 0.02 (2%).
"""

# %%
import argparse
import math
from datetime import datetime
import numpy as np
import pandas as pd
import yfinance as yf
#pip install yfinance

# Constants
TRADING_DAYS = 252


def download_price_data(tickers, start, end):
    """
    Download historical adjusted close prices for tickers.
    Returns DataFrame with adjusted close prices.
    """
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


def calc_return_stats(price_series, rf_annual=0.02):
    """
    Given a pandas Series of adjusted prices (indexed by date), compute:
      - CAGR
      - Annualized volatility
      - Sharpe ratio (annualized)
      - Max drawdown
      - Average daily return
      - Total return
    Returns a dict.
    """
    s = price_series.dropna()
    if len(s) < 2:
        return dict.fromkeys(['cagr', 'ann_vol', 'sharpe', 'max_drawdown', 'avg_daily_ret', 'total_return'], np.nan)

    # daily returns
    daily_ret = s.pct_change().dropna()

    avg_daily_ret = daily_ret.mean()
    std_daily = daily_ret.std()

    # total return
    total_return = s.iloc[-1] / s.iloc[0] - 1.0

    # CAGR
    days = (s.index[-1] - s.index[0]).days
    years = days / 365.25
    if years <= 0:
        cagr = np.nan
    else:
        cagr = (s.iloc[-1] / s.iloc[0]) ** (1.0 / years) - 1.0

    # Annualized volatility
    ann_vol = std_daily * math.sqrt(TRADING_DAYS)

    # Sharpe ratio (annualized) using rf_annual
    # If ann_vol is 0 -> NaN
    if ann_vol == 0 or np.isnan(ann_vol):
        sharpe = np.nan
    else:
        sharpe = (cagr - rf_annual) / ann_vol

    # Max drawdown
    roll_max = s.cummax()
    drawdown = (s - roll_max) / roll_max
    max_drawdown = drawdown.min()

    return {
        'cagr': cagr,
        'ann_vol': ann_vol,
        'sharpe': sharpe,
        'max_drawdown': max_drawdown,
        'avg_daily_ret': avg_daily_ret,
        'total_return': total_return
    }


def safe_get(d, key):
    try:
        return d.get(key, np.nan)
    except Exception:
        return np.nan


def extract_financial_ratios(ticker_obj):
    """
    Try to assemble a set of common financial ratios from yfinance Ticker object.
    Many fields may be missing; we attempt a best-effort calculation using financials and balance_sheet.
    Returns dictionary of ratios (may contain NaN).
    """
    info = {}
    try:
        info = ticker_obj.info or {}
    except Exception:
        info = {}

    # Basic market info from info dict (some keys may exist)
    market_cap = safe_get(info, 'marketCap')
    trailing_pe = safe_get(info, 'trailingPE')  # trailing twelve months P/E per yfinance
    forward_pe = safe_get(info, 'forwardPE')
    pb_ratio = safe_get(info, 'priceToBook')
    dividend_yield = safe_get(info, 'dividendYield')  # typically decimal (e.g., 0.01)
    beta = safe_get(info, 'beta')

    # Financial statements (dataframes) from yfinance
    # financials: income statement (columns are recent periods)
    try:
        fin = ticker_obj.financials  # typically quarterly or annual depending on yfinance
    except Exception:
        fin = None
    try:
        bs = ticker_obj.balance_sheet
    except Exception:
        bs = None
    try:
        cf = ticker_obj.cashflow
    except Exception:
        cf = None

    # Helper to get the most recent non-empty column value for a given row index label
    def recent_value(df, row_label):
        if df is None or not isinstance(df, pd.DataFrame):
            return np.nan
        for col in df.columns:
            if row_label in df.index:
                val = df.at[row_label, col]
                if pd.notna(val):
                    return val
        return np.nan

    # Try to pull key items (use column-based recent selection)
    revenue = np.nan
    gross_profit = np.nan
    operating_income = np.nan
    net_income = np.nan
    total_assets = np.nan
    total_liab = np.nan
    total_equity = np.nan
    current_assets = np.nan
    current_liab = np.nan
    ebitda = np.nan
    capex = np.nan
    oper_cashflow = np.nan
    free_cash_flow = np.nan
    try:
        # revenue row label variations
        revenue = recent_value(fin, 'Total Revenue') if fin is not None else np.nan
        if pd.isna(revenue):
            revenue = recent_value(fin, 'Revenue')
            if pd.isna(revenue):
                revenue = recent_value(fin, 'totalRevenue')
    except Exception:
        revenue = np.nan

    def pick_from_bs(label):
        return recent_value(bs, label) if bs is not None else np.nan

    try:
        gross_profit = recent_value(fin, 'Gross Profit')
    except Exception:
        gross_profit = np.nan
    try:
        operating_income = recent_value(fin, 'Operating Income') or recent_value(fin, 'OperatingIncome')
    except Exception:
        operating_income = np.nan
    try:
        net_income = recent_value(fin, 'Net Income') or recent_value(fin, 'NetIncome') or recent_value(fin, 'NetIncomeCommonStockholders')
    except Exception:
        net_income = np.nan
    try:
        ebitda = recent_value(fin, 'Ebitda') or recent_value(fin, 'EBITDA')
    except Exception:
        ebitda = np.nan

    total_assets = pick_from_bs('Total Assets')
    total_liab = pick_from_bs('Total Liab') or pick_from_bs('Total liabilities')
    total_equity = pick_from_bs('Total Stockholder Equity') or pick_from_bs('Total Stockholders Equity')
    current_assets = pick_from_bs('Total Current Assets') or pick_from_bs('Current Assets')
    current_liab = pick_from_bs('Total Current Liabilities') or pick_from_bs('Current Liabilities')

    try:
        # cashflow operations
        oper_cashflow = recent_value(cf, 'Total Cash From Operating Activities') or recent_value(cf, 'Net Cash Provided by Operating Activities')
        capex = recent_value(cf, 'Capital Expenditures') or recent_value(cf, 'Capital Expenditures')
        # free cash flow approximate
        if pd.notna(oper_cashflow) and pd.notna(capex):
            free_cash_flow = oper_cashflow + capex  # capex is usually negative; adding yields FCF
        else:
            free_cash_flow = np.nan
    except Exception:
        oper_cashflow = capex = free_cash_flow = np.nan

    # Ratios
    ratios = {}

    ratios['market_cap'] = market_cap
    ratios['trailing_pe'] = trailing_pe
    ratios['forward_pe'] = forward_pe
    ratios['price_to_book'] = pb_ratio
    ratios['dividend_yield'] = dividend_yield
    ratios['beta'] = beta

    # Profitability margins (use revenue as denominator)
    ratios['gross_margin'] = (gross_profit / revenue) if pd.notna(gross_profit) and pd.notna(revenue) and revenue != 0 else np.nan
    ratios['operating_margin'] = (operating_income / revenue) if pd.notna(operating_income) and pd.notna(revenue) and revenue != 0 else np.nan
    ratios['net_margin'] = (net_income / revenue) if pd.notna(net_income) and pd.notna(revenue) and revenue != 0 else np.nan
    ratios['ebitda_margin'] = (ebitda / revenue) if pd.notna(ebitda) and pd.notna(revenue) and revenue != 0 else np.nan

    # Leverage and liquidity
    ratios['debt_to_equity'] = (total_liab / total_equity) if pd.notna(total_liab) and pd.notna(total_equity) and total_equity != 0 else np.nan
    ratios['current_ratio'] = (current_assets / current_liab) if pd.notna(current_assets) and pd.notna(current_liab) and current_liab != 0 else np.nan
    # Returns
    ratios['roe'] = (net_income / total_equity) if pd.notna(net_income) and pd.notna(total_equity) and total_equity != 0 else np.nan
    ratios['roa'] = (net_income / total_assets) if pd.notna(net_income) and pd.notna(total_assets) and total_assets != 0 else np.nan
    # Cash flow related
    ratios['free_cash_flow'] = free_cash_flow
    ratios['fcf_margin'] = (free_cash_flow / revenue) if pd.notna(free_cash_flow) and pd.notna(revenue) and revenue != 0 else np.nan

    # revenue growth - naive: compare last two columns if available
    revenue_growth = np.nan
    if fin is not None and isinstance(fin, pd.DataFrame) and 'Total Revenue' in fin.index:
        try:
            rev_row = fin.loc[[r for r in fin.index if 'Revenue' in r or 'Total Revenue' in r]].iloc[0]
            # Columns are recent to older; take first two columns (most recent and previous)
            if rev_row.shape[0] >= 2:
                a = rev_row.iloc[0]
                b = rev_row.iloc[1]
                if pd.notna(a) and pd.notna(b) and b != 0:
                    revenue_growth = (a / b) - 1.0
        except Exception:
            revenue_growth = np.nan
    ratios['revenue_growth_recent'] = revenue_growth

    # Attach some raw fields
    ratios['_raw_revenue'] = revenue
    ratios['_raw_net_income'] = net_income
    ratios['_raw_total_assets'] = total_assets
    ratios['_raw_total_liab'] = total_liab
    ratios['_raw_total_equity'] = total_equity

    return ratios


def analyze_tickers(tickers, start, end, rf_rate=0.02, save_csv=None):
    """
    Main orchestration: downloads prices, computes statistics and fundamental ratios.
    Returns two DataFrames: price_stats_df and fundamentals_df
    """
    # Download prices
    print("Downloading price data...")
    price_df = download_price_data(tickers, start, end)

    # Compute return stats per ticker
    stats = {}
    for t in price_df.columns:
        print(f"  Computing returns for {t} ...")
        res = calc_return_stats(price_df[t], rf_annual=rf_rate)
        stats[t] = res

    stats_df = pd.DataFrame(stats).T
    stats_df.index.name = 'ticker'

    # For each ticker, pull fundamentals via yfinance.Ticker and compute ratios
    fundamentals = {}
    for t in tickers:
        print(f"  Fetching fundamentals for {t} ...")
        tk = yf.Ticker(t)
        rat = extract_financial_ratios(tk)
        fundamentals[t] = rat

    fundamentals_df = pd.DataFrame(fundamentals).T
    fundamentals_df.index.name = 'ticker'

    # Combine stats and fundamentals
    combined = stats_df.join(fundamentals_df, how='outer')

    # Some helpful additional computed fields:
    combined['sharpe'] = combined['sharpe']  # already present
    combined['annualized_return_pct'] = combined['cagr'] * 100
    combined['annualized_vol_pct'] = combined['ann_vol'] * 100
    combined['max_drawdown_pct'] = combined['max_drawdown'] * 100
    combined['dividend_yield_pct'] = combined['dividend_yield'] * 100

    # Reorder columns for readability
    col_order = [
        'cagr', 'annualized_return_pct', 'ann_vol', 'annualized_vol_pct', 'sharpe', 'max_drawdown', 'max_drawdown_pct',
        'total_return', 'avg_daily_ret',
        'market_cap', 'trailing_pe', 'forward_pe', 'price_to_book', 'beta', 'dividend_yield', 'dividend_yield_pct',
        'gross_margin', 'operating_margin', 'net_margin', 'ebitda_margin',
        'debt_to_equity', 'current_ratio', 'roe', 'roa',
        'free_cash_flow', 'fcf_margin', 'revenue_growth_recent',
        '_raw_revenue', '_raw_net_income', '_raw_total_assets', '_raw_total_liab', '_raw_total_equity'
    ]
    # Keep only those that exist
    col_order = [c for c in col_order if c in combined.columns]
    combined = combined[col_order]

    if save_csv:
        combined.to_csv(save_csv)
        print(f"Saved combined results to {save_csv}")

    return combined, price_df


def parse_args():
    p = argparse.ArgumentParser(description="Download data for tickers and compute financial metrics including Sharpe ratio.")
    p.add_argument('--tickers', nargs='+', default=['AAPL', 'MSFT', 'GOOGL', 'TSLA', 'AMZN'],
                   help='List of tickers to analyze (space separated).')
    p.add_argument('--start', type=str, default=(datetime.today().replace(year=datetime.today().year - 5).strftime('%Y-%m-%d')),
                   help='Start date for price history (YYYY-MM-DD). Default 5 years ago.')
    p.add_argument('--end', type=str, default=datetime.today().strftime('%Y-%m-%d'),
                   help='End date for price history (YYYY-MM-DD). Default today.')
    p.add_argument('--rf', type=float, default=0.02, help='Annual risk-free rate to use for Sharpe ratio (decimal). Default 0.02')
    p.add_argument('--save', type=str, default=None, help='Optional path to save CSV of combined metrics.')
    return p.parse_args()

# %%
def main():
    args = parse_args()
    combined, price_df = analyze_tickers(args.tickers, args.start, args.end, rf_rate=args.rf, save_csv=args.save)

    pd.set_option('display.max_columns', None)
    pd.set_option('display.width', 180)
    print("\n=== Combined metrics ===")
    print(combined.round(6))

    # %% Save
    # Example: save price data and combined metrics if not saved yet
    if args.save is None:
        timestr = datetime.now().strftime('%Y%m%d_%H%M%S')
        price_fn = f'prices_{timestr}.csv'
        metrics_fn = f'metrics_{timestr}.csv'
        price_df.to_csv(price_fn)
        combined.to_csv(metrics_fn)
        print(f"\nSaved price data to {price_fn} and metrics to {metrics_fn}")
    else:
        print(f"\nMetrics saved to {args.save} (price data not automatically saved).")

# %%
if __name__ == '__main__':
    main()
