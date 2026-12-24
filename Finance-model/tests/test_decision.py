import dataclasses

import numpy as np
import pandas as pd
import pytest

from inversion_mensual.config import BankConfig, Config, RulesConfig
from inversion_mensual.data import robust_z
from inversion_mensual.decision import (
    Portfolio,
    apply_decision,
    build_context,
    decide,
    size_order,
)
from inversion_mensual.model import GateResult

T = pd.Timestamp("2024-06-30")


def context(bundle, cfg):
    return build_context(bundle.asof(T), T, cfg)


def config(**rules) -> Config:
    bank = BankConfig(monthly_amount_eur=200, fee_fixed_eur=2, fee_pct=0.0, fee_min_eur=2,
                      slippage_bps=0, confirmed=True)
    return Config(bank=bank, rules=RulesConfig(conviction_hurdle=0.1, **rules))


def test_size_order_whole_shares_within_budget():
    bank = BankConfig(fee_fixed_eur=3, fee_pct=0.001, fee_min_eur=5, slippage_bps=10)
    order = size_order(200, 33.0, 0.002, bank)
    assert order.shares == int(order.shares) and order.shares >= 1
    assert order.total <= 200
    assert order.fee == pytest.approx(5.0)
    assert order.tax == pytest.approx(order.notional * 0.002)
    next_share = (order.shares + 1) * order.price
    assert next_share * 1.002 + 5 > 200


def test_size_order_unaffordable():
    assert size_order(100, 150.0, 0.0, BankConfig()) is None


def test_picks_best_stock(mini_bundle):
    cfg = config()
    decision = decide(context(mini_bundle, cfg), "fundamentales", Portfolio(), cfg)
    assert [o.ticker for o in decision.orders] == ["GOOD"]
    assert decision.ranking.loc["GOOD", "status"] == "elegido"
    assert decision.orders[0].shares == 3


def test_excluded_ticker_is_skipped(mini_bundle):
    cfg = config(excluded_tickers=("GOOD",))
    decision = decide(context(mini_bundle, cfg), "fundamentales", Portfolio(), cfg)
    assert "GOOD" not in [o.ticker for o in decision.orders]
    assert decision.ranking.loc["GOOD", "status"] == "excluido por configuración"


def test_falls_back_to_benchmark_below_hurdle(mini_bundle):
    base = config()
    cfg = dataclasses.replace(base, rules=RulesConfig(conviction_hurdle=50.0))
    decision = decide(context(mini_bundle, cfg), "fundamentales", Portfolio(), cfg)
    assert decision.orders[0].ticker == "ETF_GLOBAL"
    assert decision.orders[0].tax == 0.0


def test_utilities_cap_blocks_sector(mini_bundle):
    cfg = config(sector_caps={"Utilities": 0.01})
    ctx = context(mini_bundle, cfg)
    decision = decide(ctx, "fundamentales", Portfolio(), cfg)
    assert decision.ranking.loc["OK3", "status"].startswith("límite sectorial")


def test_existing_position_counts_towards_asset_cap(mini_bundle):
    cfg = config(max_asset_weight=0.10)
    ctx = context(mini_bundle, cfg)
    portfolio = Portfolio.from_shares({"GOOD": 300}, ctx.close, ctx.tri)
    portfolio.units["OK1"] = 100.0
    decision = decide(ctx, "fundamentales", portfolio, cfg)
    assert decision.ranking.loc["GOOD", "status"] == "límite por activo"
    assert "GOOD" not in [o.ticker for o in decision.orders]


def test_price_above_budget_goes_to_next(mini_bundle):
    prices = mini_bundle.prices.copy()
    prices.loc[prices["ticker"] == "GOOD", "close"] = 5000.0
    cfg = config()
    decision = decide(context(dataclasses.replace(mini_bundle, prices=prices), cfg),
                      "fundamentales", Portfolio(), cfg)
    assert decision.ranking.loc["GOOD", "status"] == "precio fuera de presupuesto"
    assert decision.orders and decision.orders[0].ticker != "GOOD"


def test_warns_when_min_spend_not_met(mini_bundle):
    prices = mini_bundle.prices.assign(close=150.0)
    base = config()
    cfg = dataclasses.replace(base, bank=dataclasses.replace(base.bank, min_spend_eur=190))
    decision = decide(context(dataclasses.replace(mini_bundle, prices=prices), cfg),
                      "fundamentales", Portfolio(), cfg)
    assert any("mínimo" in w for w in decision.warnings)


def test_unconfirmed_bank_settings_warn(mini_bundle):
    cfg = Config()
    decision = decide(context(mini_bundle, cfg), "fundamentales", Portfolio(), cfg)
    assert any("provisionales" in w for w in decision.warnings)


def test_multiple_orders_respect_budget(mini_bundle):
    base = config()
    cfg = dataclasses.replace(base, bank=dataclasses.replace(
        base.bank, monthly_amount_eur=1000, max_orders_per_month=2))
    decision = decide(context(mini_bundle, cfg), "fundamentales", Portfolio(), cfg)
    assert len({o.ticker for o in decision.orders}) == 2
    assert decision.spent <= 1000


def test_inactive_gate_gives_model_no_weight(mini_bundle):
    cfg = config()
    ctx = context(mini_bundle, cfg)
    contrary = pd.Series({"GOOD": -9.0, "BAD": 9.0, "OK1": 0, "OK2": 0, "OK3": 0, "OK4": 0})
    closed = GateResult(False, 10, 0.1, 0.1, 0.0)
    a = decide(ctx, "fund+modelo", Portfolio(), cfg, contrary, closed)
    b = decide(ctx, "fundamentales", Portfolio(), cfg)
    assert a.orders == b.orders


def test_active_gate_changes_score(mini_bundle):
    cfg = config()
    ctx = context(mini_bundle, cfg)
    predictions = pd.Series({"GOOD": -9.0, "BAD": 9.0, "OK1": 0.1, "OK2": 0.2, "OK3": 0.3,
                             "OK4": 0.4})
    opened = GateResult(True, 80, 0.2, 0.1, 3.0)
    active = decide(ctx, "fund+modelo", Portfolio(), cfg, predictions, opened)
    baseline = decide(ctx, "fundamentales", Portfolio(), cfg)
    assert active.ranking.loc["GOOD", "score"] < baseline.ranking.loc["GOOD", "score"]


def test_apply_decision_books_cost_and_cash(mini_bundle):
    cfg = config()
    ctx = context(mini_bundle, cfg)
    portfolio = Portfolio()
    decision = decide(ctx, "fundamentales", portfolio, cfg)
    apply_decision(decision, portfolio, ctx)
    assert portfolio.total(ctx.tri) == pytest.approx(200 - decision.orders[0].fee)
    assert portfolio.cash == pytest.approx(200 - decision.orders[0].total)


def test_decide_is_pure(mini_bundle):
    cfg = config()
    ctx = context(mini_bundle, cfg)
    portfolio = Portfolio()
    first = decide(ctx, "fundamentales", portfolio, cfg)
    second = decide(ctx, "fundamentales", portfolio, cfg)
    assert first.orders == second.orders and portfolio.units == {}


def test_robust_z_handles_outlier_and_constant():
    x = pd.Series([1.0, 2.0, 3.0, 4.0, 1000.0, np.nan])
    z = robust_z(x)
    assert z.max() == 3.0 and np.isnan(z.iloc[-1])
    assert robust_z(pd.Series([2.0, 2.0, 2.0])).eq(0).all()
