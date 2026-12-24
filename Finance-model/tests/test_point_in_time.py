"""La prueba más importante: alterar el futuro no puede cambiar el pasado."""

import dataclasses

import numpy as np
import pandas as pd
import pytest

from inversion_mensual.data import DataBundle
from inversion_mensual.decision import Portfolio, decide
from inversion_mensual.fundamentals import compute_metrics
from inversion_mensual.macro import latest_known_series
from inversion_mensual.model import ic_table, model_gate, training_set
from inversion_mensual.pipeline import prepare


def corrupt_future(bundle: DataBundle, t: pd.Timestamp) -> DataBundle:
    """Sustituye por ruido todo lo publicado después de ``t``."""
    rng = np.random.default_rng(99)
    prices = bundle.prices.copy()
    mask = prices["date"] > t
    factor = rng.uniform(0.2, 5.0, mask.sum())
    prices.loc[mask, "close"] *= factor
    prices.loc[mask, "tri"] *= factor

    fundamentals = bundle.fundamentals.copy()
    mask = fundamentals["available_date"] > t
    fundamentals.loc[mask, ["ebit", "net_income", "equity"]] *= rng.uniform(-3, 3, (mask.sum(), 3))

    macro = bundle.macro.copy()
    mask = macro["available_date"] > t
    macro.loc[mask, "value"] *= rng.uniform(0.2, 5.0, mask.sum())

    news = bundle.news.copy()
    mask = news["date"] > t
    news.loc[mask, "tone"] = rng.normal(0, 9, mask.sum())

    corporate = bundle.corporate.copy()
    mask = corporate["available_date"] > t
    corporate.loc[mask, "tone"] = rng.normal(0, 9, mask.sum())

    universe = bundle.universe.copy()
    alive = universe["ticker"].ne("ETF_GLOBAL") & universe["end_date"].isna()
    universe.loc[universe.index[alive][:3], "end_date"] = t + pd.DateOffset(months=2)
    return dataclasses.replace(bundle, prices=prices, fundamentals=fundamentals, macro=macro,
                               news=news, corporate=corporate, universe=universe)


@pytest.fixture(scope="module")
def prepared_pair(small_bundle, fast_cfg):
    t = small_bundle.month_ends()[-12]  # Enero: las cuentas de diciembre siguen sin publicar.
    original = prepare(small_bundle, fast_cfg)
    corrupted = prepare(corrupt_future(small_bundle, t), fast_cfg)
    return t, original, corrupted


def test_context_ignores_future(prepared_pair):
    t, original, corrupted = prepared_pair
    a, b = original.contexts[t], corrupted.contexts[t]
    pd.testing.assert_frame_equal(a.metrics, b.metrics)
    pd.testing.assert_frame_equal(a.sentiment, b.sentiment)
    assert a.regime == b.regime and a.mood == b.mood


def test_model_predictions_ignore_future(prepared_pair):
    t, original, corrupted = prepared_pair
    a = original.oos.loc[original.oos["date"] <= t].reset_index(drop=True)
    b = corrupted.oos.loc[corrupted.oos["date"] <= t].reset_index(drop=True)
    assert len(a) > 0
    pd.testing.assert_frame_equal(a, b)


def test_decision_ignores_future(prepared_pair, fast_cfg):
    t, original, corrupted = prepared_pair
    decisions = []
    for prepared in (original, corrupted):
        current = prepared.oos.loc[prepared.oos["date"] == t].set_index("ticker")["model_pred"]
        gate = model_gate(ic_table(prepared.panel, prepared.oos), t, fast_cfg.model)
        decisions.append(decide(prepared.contexts[t], "completo", Portfolio(), fast_cfg,
                                current, gate))
    assert decisions[0].orders == decisions[1].orders
    assert decisions[0].gate == decisions[1].gate
    pd.testing.assert_frame_equal(decisions[0].ranking, decisions[1].ranking)


def test_training_excludes_unrealised_labels(prepared_pair):
    t, original, _ = prepared_pair
    train = training_set(original.panel, t)
    assert not train.empty
    assert train["label_date"].max() <= t
    assert train["date"].max() <= t - pd.DateOffset(months=11)


def test_restatement_only_visible_once_published(mini_bundle, fast_cfg):
    restated = mini_bundle.fundamentals.query("ticker == 'OK1'").copy()
    restated["ebit"] = 9999.0
    restated["available_date"] = pd.Timestamp("2024-05-15")
    fundamentals = pd.concat([mini_bundle.fundamentals, restated], ignore_index=True)
    bundle = dataclasses.replace(mini_bundle, fundamentals=fundamentals)

    prices = bundle.prices.assign(date=pd.Timestamp("2024-04-30"))
    earlier = dataclasses.replace(bundle, prices=prices)
    t = pd.Timestamp("2024-04-30")
    before = compute_metrics(earlier.asof(t), t, fast_cfg.fundamentals)

    t = pd.Timestamp("2024-06-30")
    after = compute_metrics(bundle.asof(t), t, fast_cfg.fundamentals)
    assert after.loc["OK1", "earnings_yield"] > 10 * before.loc["OK1", "earnings_yield"]


def test_macro_uses_latest_known_vintage():
    d = pd.Timestamp("2024-01-31")
    macro = pd.DataFrame({
        "series": ["X", "X"], "date": [d, d],
        "available_date": [pd.Timestamp("2024-02-15"), pd.Timestamp("2024-03-15")],
        "value": [1.0, 2.0],
    })
    empty = pd.DataFrame(columns=["start_date", "end_date", "date", "available_date"])
    bundle = DataBundle(empty, empty, empty, macro, empty, empty)
    assert latest_known_series(bundle.asof(pd.Timestamp("2024-02-29")), "X").iloc[-1] == 1.0
    assert latest_known_series(bundle.asof(pd.Timestamp("2024-03-31")), "X").iloc[-1] == 2.0


def test_delisted_stock_keeps_last_value_in_labels(prepared_pair, small_bundle):
    _, original, _ = prepared_pair
    gone = small_bundle.universe.dropna(subset=["end_date"])
    if gone.empty:
        pytest.skip("Sin bajas en esta semilla")
    panel = original.panel[original.panel["ticker"].isin(gone["ticker"])]
    last_dates = panel.groupby("ticker")["date"].max()
    rows = panel.merge(last_dates.rename("last"), on="ticker")
    cutoff = small_bundle.month_ends()[-1] - pd.DateOffset(months=12)
    final = rows.loc[(rows["date"] == rows["last"]) & (rows["date"] <= cutoff)]
    assert not final.empty and final["label"].notna().all()
