import dataclasses

import numpy as np
import pandas as pd
import pytest

from inversion_mensual.backtest import months_to_detect, xirr_monthly
from inversion_mensual.config import (
    Config,
    FundamentalsConfig,
    MacroConfig,
    SentimentConfig,
    load_config,
)
from inversion_mensual.data import DataBundle, DataContractError, validate
from inversion_mensual.decision import Portfolio, build_context, decide
from inversion_mensual.fundamentals import compute_metrics, score_fundamentals
from inversion_mensual.macro import classify_regime
from inversion_mensual.model import GateResult, ic_table, model_gate, newey_west_tstat
from inversion_mensual.sentiment import asset_sentiment, market_mood
from inversion_mensual.sources import parse_fred, parse_gdelt_tone
from inversion_mensual.textscore import LexiconScorer, anonymise, headlines_to_news

T = pd.Timestamp("2024-06-30")


def test_score_prefers_cheap_and_profitable(mini_bundle):
    cfg = FundamentalsConfig()
    metrics = compute_metrics(mini_bundle.asof(T), T, cfg)
    scores = score_fundamentals(metrics, cfg)
    assert scores["fund_z"].idxmax() == "GOOD"
    assert scores["fund_z"].idxmin() == "BAD"


def test_quality_tilt_shifts_weight(mini_bundle):
    cfg = FundamentalsConfig()
    metrics = compute_metrics(mini_bundle.asof(T), T, cfg)
    neutral = score_fundamentals(metrics, cfg, 0.0)
    tilted = score_fundamentals(metrics, cfg, 0.2)
    expected = 0.3 * neutral["value_z"] + 0.7 * neutral["quality_z"]
    pd.testing.assert_series_equal(tilted["fund_z"], expected, check_names=False)


def test_negative_equity_does_not_look_cheap(mini_bundle):
    fundamentals = mini_bundle.fundamentals.copy()
    fundamentals.loc[fundamentals["ticker"] == "BAD", "equity"] = -500.0
    bundle = dataclasses.replace(mini_bundle, fundamentals=fundamentals)
    metrics = compute_metrics(bundle.asof(T), T, FundamentalsConfig())
    assert metrics.loc["BAD", "book_to_price"] < 0
    assert np.isnan(metrics.loc["BAD", "roe"])


def test_stale_reports_are_dropped(mini_bundle):
    cfg = FundamentalsConfig(max_age_months=3)
    assert compute_metrics(mini_bundle.asof(T), T, cfg).empty


def _macro_frame(name: str, values: np.ndarray) -> pd.DataFrame:
    dates = pd.date_range(end=T, periods=len(values), freq="ME")
    return pd.DataFrame({"series": name, "date": dates, "available_date": dates,
                         "value": values})


def test_regime_stress_tilts_towards_quality(mini_bundle):
    calm = np.r_[np.full(59, 3.0) + np.sin(np.arange(59)) * 0.1, 3.0]
    stress = np.r_[np.full(59, 3.0) + np.sin(np.arange(59)) * 0.1, 9.0]
    cfg = MacroConfig()
    results = []
    for path in (calm, stress):
        bundle = dataclasses.replace(mini_bundle, macro=_macro_frame("BAMLH0A0HYM2", path))
        results.append(classify_regime(bundle.asof(T), cfg))
    assert results[1].quality_tilt > results[0].quality_tilt
    assert results[1].quality_tilt <= cfg.max_tilt
    assert results[1].label == "sin datos suficientes"


def test_market_mood_is_contrarian(mini_bundle):
    base = np.sin(np.arange(59)) + 20
    cfg = SentimentConfig(positioning=(("VIXCLS", -1, "level"),))
    panic = dataclasses.replace(mini_bundle, macro=_macro_frame("VIXCLS", np.r_[base, 60.0]))
    euphoria = dataclasses.replace(mini_bundle, macro=_macro_frame("VIXCLS", np.r_[base, 5.0]))
    assert market_mood(panic.asof(T), cfg).label == "miedo extremo"
    assert market_mood(panic.asof(T), cfg).quality_tilt < 0
    assert market_mood(euphoria.asof(T), cfg).label == "euforia"
    assert market_mood(euphoria.asof(T), cfg).quality_tilt > 0


def _news_bundle(mini_bundle, last_tone, last_volume, shock_ago=0):
    dates = pd.date_range(end=T, periods=30, freq="ME")
    rng = np.random.default_rng(0)
    rows = [(k, d, rng.normal(0, 0.2), 30 * np.exp(rng.normal(0, 0.1)))
            for k in mini_bundle.universe["ticker"] for d in dates]
    news = pd.DataFrame(rows, columns=["ticker", "date", "tone", "volume"])
    mask = (news["ticker"] == "GOOD") & (news["date"] == dates[-1 - shock_ago])
    news.loc[mask, ["tone", "volume"]] = [last_tone, last_volume]
    earlier = [mini_bundle.prices.assign(date=d) for d in dates[-4:-1]]
    latest = mini_bundle.prices.assign(
        tri=np.where(mini_bundle.prices["ticker"] == "GOOD", 80.0, 50.0))
    prices = pd.concat([*earlier, latest], ignore_index=True)
    return dataclasses.replace(mini_bundle, news=news, prices=prices)


def test_shock_veto_with_cooldown(mini_bundle):
    cfg = SentimentConfig()
    now = asset_sentiment(_news_bundle(mini_bundle, -9, 500).asof(T), cfg)
    later = asset_sentiment(_news_bundle(mini_bundle, -9, 500, shock_ago=2).asof(T), cfg)
    expired = asset_sentiment(_news_bundle(mini_bundle, -9, 500, shock_ago=3).asof(T), cfg)
    assert now.loc["GOOD", "veto_shock"] and later.loc["GOOD", "veto_shock"]
    assert not expired.loc["GOOD", "veto_shock"]


def test_negative_tone_without_attention_is_not_a_shock(mini_bundle):
    out = asset_sentiment(_news_bundle(mini_bundle, -9, 30).asof(T), SentimentConfig())
    assert not out.loc["GOOD", "veto_shock"]


def test_crowded_veto_needs_price_run_up(mini_bundle):
    out = asset_sentiment(_news_bundle(mini_bundle, 9, 500).asof(T), SentimentConfig())
    assert out.loc["GOOD", "veto_crowded"]
    assert out["veto_crowded"].sum() == 1


def test_veto_only_applies_with_sentiment_layer(mini_bundle):
    bundle = _news_bundle(mini_bundle, -9, 500)
    cfg = Config()
    ctx = build_context(bundle.asof(T), T, cfg)
    with_layer = decide(ctx, "fund+sentimiento", Portfolio(), cfg)
    without = decide(ctx, "fundamentales", Portfolio(), cfg)
    assert with_layer.ranking.loc["GOOD", "status"] == "veto: shock de noticias"
    assert without.ranking.loc["GOOD", "status"] != "veto: shock de noticias"


def test_gate_needs_months_and_evidence():
    dates = pd.date_range("2010-01-31", periods=80, freq="ME")
    rng = np.random.default_rng(1)
    table = pd.DataFrame({
        "ic_model": 0.25 + rng.normal(0, 0.05, 80), "ic_score": 0.05 + rng.normal(0, 0.05, 80),
        "label_date": dates + pd.offsets.MonthEnd(12),
    }, index=dates)
    from inversion_mensual.config import ModelConfig
    cfg = ModelConfig()
    assert model_gate(table, dates[-1] + pd.offsets.MonthEnd(12), cfg).active
    assert not model_gate(table, dates[30], cfg).active
    worse = table.assign(ic_model=table["ic_score"] - 0.1)
    assert not model_gate(worse, dates[-1] + pd.offsets.MonthEnd(12), cfg).active


def test_gate_only_counts_realised_labels():
    dates = pd.date_range("2010-01-31", periods=24, freq="ME")
    table = pd.DataFrame({"ic_model": 0.2, "ic_score": 0.1,
                          "label_date": dates + pd.offsets.MonthEnd(12)}, index=dates)
    from inversion_mensual.config import ModelConfig
    assert model_gate(table, dates[-1], ModelConfig()).months == 12


def test_ic_table_empty_is_closed():
    from inversion_mensual.config import ModelConfig
    gate = model_gate(ic_table(pd.DataFrame(), pd.DataFrame()), T, ModelConfig())
    assert isinstance(gate, GateResult) and not gate.active and gate.months == 0


def test_newey_west_shrinks_tstat_under_autocorrelation():
    rng = np.random.default_rng(2)
    noise = rng.normal(0.05, 1, 400)
    overlapped = pd.Series(noise).rolling(12).mean().dropna() + 0.05
    assert abs(newey_west_tstat(overlapped, 11)) < abs(newey_west_tstat(overlapped, 0))


def test_xirr_known_value():
    contributions = pd.Series([100.0] * 12)
    final = sum(100 * 1.1 ** ((12 - m) / 12) for m in range(12))
    assert xirr_monthly(contributions, final) == pytest.approx(0.10, abs=1e-6)


def test_months_to_detect_is_decades_for_small_edges():
    assert months_to_detect(0.02, 0.08) / 12 > 90
    assert months_to_detect(0.0, 0.08) == float("inf")


def test_contract_rejects_future_publication(mini_bundle):
    fundamentals = mini_bundle.fundamentals.copy()
    fundamentals["available_date"] = fundamentals["period_end"] - pd.Timedelta(days=1)
    with pytest.raises(DataContractError, match="available_date"):
        validate(dataclasses.replace(mini_bundle, fundamentals=fundamentals))


def test_contract_warns_about_survivorship(mini_bundle):
    assert any("supervivencia" in w for w in validate(mini_bundle))


def test_contract_rejects_missing_column(mini_bundle):
    bad: DataBundle = dataclasses.replace(mini_bundle, prices=mini_bundle.prices.drop(columns="tri"))
    with pytest.raises(DataContractError, match="tri"):
        validate(bad)


def test_parse_fred_keeps_vintages_and_skips_missing():
    payload = {"observations": [
        {"realtime_start": "2024-02-15", "realtime_end": "2024-03-14", "date": "2024-01-01",
         "value": "1.5"},
        {"realtime_start": "2024-03-15", "realtime_end": "9999-12-31", "date": "2024-01-01",
         "value": "1.6"},
        {"realtime_start": "2024-02-15", "realtime_end": "9999-12-31", "date": "2024-02-01",
         "value": "."},
    ]}
    frame = parse_fred(payload, "X")
    assert len(frame) == 2 and frame["available_date"].is_monotonic_increasing


def test_parse_gdelt_tone():
    payload = {"timeline": [{"series": "Average Tone", "data": [
        {"date": "20240101T000000Z", "value": -1.5}]}]}
    frame = parse_gdelt_tone(payload, "AAA")
    assert frame.iloc[0]["value"] == -1.5 and frame.iloc[0]["date"] == pd.Timestamp("2024-01-01")


def test_anonymise_replaces_longest_alias_first():
    text = anonymise("Banco Sabadell sube; Sabadell gana", ["Sabadell", "Banco Sabadell"])
    assert "Sabadell" not in text and text.count("LA EMPRESA") == 2


def test_headlines_to_news_deduplicates_and_aggregates():
    articles = pd.DataFrame({
        "ticker": ["A", "A", "A"], "published_at": ["2024-01-02 10:00"] * 3,
        "title": ["A supera previsiones con beneficio récord", "A pierde y recorta",
                  "A pierde y recorta"],
    })
    news = headlines_to_news(articles, LexiconScorer(), {"A": ["A"]})
    assert news.iloc[0]["volume"] == 2 and news.iloc[0]["tone"] == pytest.approx(0.0)


def test_load_config_rejects_unknown_keys(tmp_path):
    path = tmp_path / "c.toml"
    path.write_text("[bank]\nmonthly_amount_eur = 150\nimporte = 1\n", encoding="utf-8")
    with pytest.raises(ValueError, match="importe"):
        load_config(path)


def test_example_config_loads():
    cfg = load_config("config.ejemplo.toml")
    assert cfg.bank.monthly_amount_eur > 0 and not cfg.bank.confirmed
    assert isinstance(cfg.macro.growth[0], tuple)
    assert cfg.rules.sector_caps["Utilities"] == pytest.approx(0.10)


@pytest.mark.parametrize("rule", ['["AAA"]', "{ include = [] }", '{ only = ["AAA"] }',
                                  '{ include = ["A"], exclude = ["B"] }', '{ include = "AAA" }'])
def test_result_groups_are_validated(tmp_path, rule):
    path = tmp_path / "c.toml"
    path.write_text(f'[results.groups]\nMal = {rule}\n', encoding="utf-8")
    with pytest.raises(ValueError, match="Mal"):
        load_config(path)
    path.write_text("[results.groups]\n" + "\n".join(
        f'g{i} = {{ include = ["A"] }}' for i in range(7)), encoding="utf-8")
    with pytest.raises(ValueError, match="máximo 6"):
        load_config(path)
