import pandas as pd
import pytest

from inversion_mensual.config import Config, ModelConfig
from inversion_mensual.data import DataBundle
from inversion_mensual.synthetic import make_synthetic


@pytest.fixture(scope="session")
def fast_cfg() -> Config:
    return Config(model=ModelConfig(n_estimators=20, min_train_months=18, refit_every_months=6,
                                    gate_min_months=6))


@pytest.fixture(scope="session")
def small_bundle() -> DataBundle:
    return make_synthetic(seed=3, months=84, n_stocks=24)


def _fundamental(ticker, ebit, equity, net_income, year=2023):
    period_end = pd.Timestamp(f"{year}-12-31")
    return {
        "ticker": ticker, "period_end": period_end,
        "available_date": period_end + pd.Timedelta(days=60), "revenue": 1000.0,
        "gross_profit": 400.0, "ebit": ebit, "net_income": net_income, "fcf": ebit * 0.7,
        "equity": equity, "assets": 2000.0, "debt": 300.0, "cash": 200.0,
        "dividends": 30.0, "shares_out": 100.0,
    }


@pytest.fixture
def mini_bundle() -> DataBundle:
    """Seis acciones, una claramente mejor (GOOD), y un ETF asequible."""
    rows = [("GOOD", "Industrials", "DE"), ("OK1", "Industrials", "DE"),
            ("OK2", "Industrials", "FR"), ("BAD", "Industrials", "ES"),
            ("OK3", "Utilities", "ES"), ("OK4", "Utilities", "IT")]
    universe = pd.DataFrame([
        {"ticker": t, "name": t, "sector": s, "country": c, "asset_type": "stock",
         "start_date": pd.Timestamp("2015-01-31"), "end_date": pd.NaT} for t, s, c in rows
    ] + [{"ticker": "ETF_GLOBAL", "name": "ETF", "sector": "Fondo", "country": "IE",
          "asset_type": "etf", "start_date": pd.Timestamp("2015-01-31"), "end_date": pd.NaT}])
    t = pd.Timestamp("2024-06-30")
    prices = pd.DataFrame([{"date": t, "ticker": k, "close": 50.0, "tri": 50.0}
                           for k in universe["ticker"]])
    fundamentals = pd.DataFrame([
        _fundamental("GOOD", 900, 1800, 500), _fundamental("OK1", 400, 1000, 150),
        _fundamental("OK2", 350, 900, 130), _fundamental("BAD", 50, 300, -40),
        _fundamental("OK3", 420, 1000, 150), _fundamental("OK4", 380, 950, 140),
    ])
    empty_macro = pd.DataFrame(columns=["series", "date", "available_date", "value"])
    empty_news = pd.DataFrame(columns=["ticker", "date", "tone", "volume"])
    empty_corp = pd.DataFrame(columns=["ticker", "date", "available_date", "tone"])
    return DataBundle(universe, prices, fundamentals, empty_macro, empty_news, empty_corp)
