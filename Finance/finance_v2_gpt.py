# %% Libraries
# ! pandas numpy matplotlib seaborn scipy
from datetime import datetime

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import yfinance as yf
from IPython.display import display

# import seaborn as sns
# from scipy.stats import skew, kurtosis

TRADING_DAYS = 252
plt.style.use("seaborn-v0_8")


# %% Download price data
def get_price_data(tickers, start="2015-01-01", end=None):
    df = yf.download(tickers, start=start, end=end, progress=False)["Adj Close"]
    if isinstance(df, pd.Series):
        df = df.to_frame()
    return df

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


# %% Performance metrics
def compute_metrics(prices, rf=0.02):
    metrics = {}
    returns = prices.pct_change().dropna()

    daily_mean = returns.mean()
    daily_std  = returns.std()

    ann_return = (1 + daily_mean)**TRADING_DAYS - 1
    ann_vol = daily_std * np.sqrt(TRADING_DAYS)

    sharpe = (ann_return - rf) / ann_vol
    sortino = (ann_return - rf) / (returns[returns < 0].std() * np.sqrt(TRADING_DAYS))

    cum = (1 + returns).cumprod()
    peak = cum.cummax()
    dd = (cum - peak) / peak
    max_dd = dd.min()

    calmar = ann_return / abs(max_dd)

    # Omega ratio (threshold=0)
    omega = (returns[returns > 0].sum()) / abs(returns[returns < 0].sum())

    VaR_95 = returns.quantile(0.05)
    VaR_99 = returns.quantile(0.01)

    ES_95 = returns[returns <= VaR_95].mean()
    ES_99 = returns[returns <= VaR_99].mean()

    metrics["Annual Return"] = ann_return
    metrics["Annual Vol"] = ann_vol
    metrics["Sharpe"] = sharpe
    metrics["Sortino"] = sortino
    metrics["Calmar"] = calmar
    metrics["Max Drawdown"] = max_dd
    metrics["Omega"] = omega
    metrics["Skew"] = returns.skew()
    metrics["Kurtosis"] = returns.kurtosis()
    metrics["VaR 95%"] = VaR_95
    metrics["VaR 99%"] = VaR_99
    metrics["ES 95%"] = ES_95
    metrics["ES 99%"] = ES_99

    return pd.DataFrame(metrics)


# %% Download data  # TODO: sacar a csv con columna 'exe'
tickers = [
    # # https://finance.yahoo.com/research-hub/screener/?guccounter=1
    # # Empresas USA -------------------------------------------------------------
    # # The magnificent 7
    "AAPL",  # Apple
    "MSFT",  # Microsoft
    "GOOGL", # Google
    "TSLA",  # Tesla
    "AMZN",  # Amazon
    "NVDA",  # Nvidia
    "META",  # Meta
    "NFLX",  # Netflix
    "MAGS",  # Combined of the magnificent 7
    # # Abante -------------------------------------------------------------------
    # "0P00000MF3.F",   # Abante Bolsa FI
    # "0P00000MF9.F",   # Abante Selección FI (0P00000MF9.F)
    # # TODO: indices contra los que comparar a abante
    # #    vs Estrategias pasivas basicas tipo Boglehead?
    # Sector Eléctrico Español -------------------------------------------------
    "ELE.MC",  # Endesa, Sociedad Anonima (ELE.MC)
    # "ENA.DE",  # Endesa S.A. ¿¿CUal es la diferencia??
    "IBE.MC",  # Iberdrola, SA (IBE.MC)
    # "REP.MC",  # Repsol, SA (REP.MC)
    "REP.HM",  # Repsol SA (REP.HM)
    "EDP.LS",  # EDP, SA ()
    "RED.MC",  # Redeia Corporación, SA (RED.MC)
    # TODO: Solaria (Cotiza en IBEX35) y otros
    # # Main Banks -------------------------------------------------------------
    # # Santander
    # # ...
    # # Main Coins -------------------------------------------------------------
    # "EURUSD",    #  EUR / USD Euro      - Dólar USA            EURUSD=X
    # "USDEUR",    #  USD / EUR Dólar USA - Euro                 USDEUR=X
    # "USDGBP",    #  USD / GBP Dólar USA - Libra esterlina      USDGBP=X
    # "USDJPY",    #  USD / JPY Dólar USA - Yen japonés          USDJPY=X
    # "USDCNY",    #  USD / CNY Dólar USA - Yuan chino (onshore) USDCNY=X
    # "USDRUB",    #  USD / RUB Dólar USA - Rublo ruso           USDRUB=X
    # # # Main stocks ############################################################
    # "^STOXX50E", # Euro Stoxx 50 Zona euro 50 mayores blue chips de la eurozona
    # "^N225",     # Nikkei 225    Japón 225 mayores empresas japonesas
    # "^GSPC",     # S&P 500 EE. UU.500 mayores empresas USA
    # "^SSEC",     # Shanghai Composite China Mercado A‑shares Shanghái
    # # USA --------------------------------------------------------
    # "^DJI",      # Dow Jones Industrial Average
    # "^IXIC",     # Nasdaq Composite
    # "^NDX",      # Nasdaq 100
    # "^RUT",      # Russell 2000
    # # Europa --------------------------------------------------------
    # "^GDAXI",      # DAX 40 Alemania 
    # "^FCHI",       # CAC 40 Francia 
    # "^IBEX",       # IBEX 35España 
    # "^FTSE",       # FTSE 100Reino Unido 
    # "^FTMIB",      # FTSE MIB Italia 
    # "^AEX",        # AEX Países Bajos 
    # "^STOXX",      # STOXX Europe 600 Europa 
    # # Asia --------------------------------------------------------
    # "^HSI",        # Hang Seng Hong Kong      
    # "000300.SS",   # CSI 300 China            
    # "399106.SZ",   # Shenzhen Composite China 
    # "^TOPX",       # TOP IX Japón             
    # "^KS11",       # Kospi Corea del Sur      
    # "^AXJO",       # S&P/ASX 200 Australia    
    # "^NSEI",       # Nifty 50 India           
    # "^BSESN",      # Sensex India             
    # Otros --------------------------------------------------------
    # A cuanto cotiza la bolsa de cada pais vs los bonos de dicho pais
    # Deuda de cada pais
    # # Materias primas ##########################################################
    # # TODO: Cemento
    # # Metales preciosos --------------------------------------------------------
    # "CL=F",          # WTI Crude Petróleo USA        
    # "BZ=F",          # Brent CrudePetróleo Europa    
    # "NG=F",          # Natural Gas Henry Hub         
    # "HO=F",          # Heating Oil Destilados        
    # "RB=F",          # Gasoline (RBOB) Gasolina USA  
    # "ICE-GASOIL.NG", # Gasoil (ICE) Diésel Europa    
    # # TODO: Carbon
    # # TODO: Queroseno
    # # TODO: Fueloil?
    # # TODO: Uranio?
    # # TODO: Hidrogeno verde/gris?
    # # Metales preciosos --------------------------------------------------------
    # "GC=F",   # Oro     
    # "SI=F",   # Plata   
    # "PL=F",   # Platino 
    # "PA=F",   # Paladio 
    # # Metales industriales -----------------------------------------------------
    # "HG=F",    # Cobre    Redes, electrificación  
    # "ALI=F",   # Aluminio Transporte, renovables  
    # "NI=F",    # Níquel   Baterías                
    # "ZNC=F",   # Zinc     Construcción            
    # # TODO: Lithium  
    # # Acero -----------------------------------------------------
    # "HRC=F",   # Hot‑Rolled Coil SteelCME (USA) 
    # "RB=F",    # Rebar (corrugado) SHFE (China)A cero construcción 
    # "HC=F",    # Hot‑Rolled Coil (HRC)SHFEAcero plano 
    # "TIO1!",   # Iron Ore 62% Fe Benchmark global 
    # "IO62=F",  # Iron Ore
    # # Agricultura --------------------------------------------------------------
    # "ZW=F",  # Trigo 
    # "ZC=F",  # Maíz 
    # "ZS=F",  # Soja 
    # "KC=F",  # Café 
    # "SB=F",  # Azúcar 
    # # TODO: Fertilizantes / amoniaco?
    # # TODO: Chocolate?
    # # Agregados ----------------------------------------------------------------
    # "SP500", # 
    # "^SPGSCI", # S&P GSCI Índice global commodities         
    # "^BCOM",   # Bloomberg Commodity IndexBroad commodities 
    # "^RICI",   # Rogers Commodity Index Materias primas reales
    # "MSCI",   # MSCI World
    # "^MSCI",   # MSCI World
    # "^WUTI",  # MSCI World Utilities
    # "INDS", # SPDR MSCI World Industrials ETF  
    # # MSCI World Electric (No existe)
    # "CGUS",     # iShares MSCI Global Capital Goods ETF # MSCI World Capital Goods
    # "^NYZLEAN", # MSCI World Renewables +IPP
    # "ICLN",     # iShares Global Clean Energy
    # "RNRG",     # Global X Renewable Energy Producer
    # # MSCI Emerging Markets
    # # MSCI ACWI
    # # Otros sectores ###########################################################
    # # https://www.msci.com/documents/10199/178e6643-6ae6-47b9-82be-e1fc565ededb
    # # Information Technology 27.61%
    # # Financials 15.99% 
    # # Industrials 11.76%
    # # Consumer Discretionary 9.3%
    # # Communication Services 9.04%
    # # Health Care 8.77%
    # # Consumer Staples 5.31%
    # # Energy 4.21%
    # # Materials 3.45%
    # # Utilities 2.74%
    # # Real Estate 1.83%
    # # Nuevos elementos: Bio-tecnología, Quantum, ...
    # # Otros elementos ----------------------------------------------------------
    # # Fletes?
    # # Futuros power europa?
    # # Para cada uno de estos, a cuanto cotiza hoy y a cuanto cotiza su futuro a 1Y /  5Y
    ]

# prices = get_price_data(tickers, start="2018-01-01")
prices = download_price_data(
    tickers, 
    start="2026-04-01",  #start="2020-01-01", 
    end=datetime.today().strftime('%Y-%m-%d'))
returns = prices.pct_change().dropna()

prices.tail()

# %%
# pd_kwargs = dict(decimal='.', sep=';', encoding='cp1252')
# prices.to_csv('precios_acc.csv', **pd_kwargs)

# %% Show metrics
metrics = compute_metrics(prices)
# metrics.style.format("{:.4f}")
display(metrics)

# %% Visual
# %% Cumulative returns
cum = (1 + returns).cumprod()

plt.figure(figsize=(12, 6))
plt.plot(cum)
plt.title("Cumulative Returns")
plt.grid(True)
plt.legend(cum.columns)
plt.show()

# %% Rolling volatility
plt.figure(figsize=(12, 6))
(returns.rolling(30).std() * np.sqrt(TRADING_DAYS)).plot()
plt.title("Rolling 30-Day Annualized Volatility")
plt.grid(True)
plt.show()

# %% Rolling sharpe
rolling_sharpe = (
    returns.rolling(30).mean() * TRADING_DAYS 
) / (
    returns.rolling(30).std() * np.sqrt(TRADING_DAYS)
)

plt.figure(figsize=(12, 6))
rolling_sharpe.plot()
plt.title("Rolling 30-Day Sharpe Ratio")
plt.grid(True)
plt.show()

#%% Draw down
cum = (1 + returns).cumprod()
peak = cum.cummax()
dd = (cum - peak) / peak

plt.figure(figsize=(12, 5))
dd.plot()
plt.title("Drawdowns")
plt.grid(True)
plt.show()

# %% Histogram of daily returns
returns.plot(kind='hist', bins=80, alpha=0.6, figsize=(10, 5))
plt.title("Distribution of Daily Returns")
plt.grid(True)
plt.show()

# %% 7 Fundamentals (optional)
def get_fundamental_ratios(ticker):
    t = yf.Ticker(ticker)
    info = t.info

    ratios = {
        "P/E": info.get("trailingPE"),
        "Forward P/E": info.get("forwardPE"),
        "P/B": info.get("priceToBook"),
        "ROE": info.get("returnOnEquity"),
        "ROA": info.get("returnOnAssets"),
        "Gross Margin": info.get("grossMargins"),
        "Operating Margin": info.get("operatingMargins"),
        "Net Margin": info.get("profitMargins"),
        "Debt/Equity": info.get("debtToEquity"),
        "Current Ratio": info.get("currentRatio")
    }
    return pd.Series(ratios)

funds = pd.DataFrame({t: get_fundamental_ratios(t) for t in tickers})
funds

#%%

