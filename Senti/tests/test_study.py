import numpy as np
import pandas as pd
import pytest

from senti.sources.power import parse_omie
from senti.study import equity, power, runner
from senti.study.power_calc import min_detectable_r


def panel(seed, effect=0.0, days=200, firms=5):
    """Retornos con un factor comun por dia, para que agrupar por fecha importe."""
    rng = np.random.default_rng(seed)
    n = days * firms
    day = np.repeat(np.arange(days), firms)
    signal = rng.normal(size=days)[day]
    frame = pd.DataFrame({c: rng.normal(size=n) for c in equity.CONTROLS} | {"signal": signal})
    frame["abnormal"] = effect * signal + rng.normal(size=days)[day] + rng.normal(size=n)
    frame["ticker"], frame["date"] = np.tile(list("abcde"), days), day
    return frame


def test_no_effect_rejects_about_five_percent():
    rejections = np.mean([equity.contrast(panel(s), [], ["signal"])["p"] < 0.05 for s in range(200)])
    assert 0.01 <= rejections <= 0.10


def test_injected_effect_is_found():
    assert equity.contrast(panel(1, effect=0.4), [], ["signal"])["p"] < 0.001


def test_power_model_finds_useful_variable_only():
    rng = np.random.default_rng(0)
    index = pd.date_range("2025-01-01", periods=300).strftime("%Y-%m-%d")
    data = pd.DataFrame({"base": rng.normal(size=300), "news": rng.normal(size=300),
                         "noise": rng.normal(size=300)}, index=index)
    data["price"] = 50 + data["base"] + 3 * data["news"] + rng.normal(size=300)

    def err(cols):
        return power.rolling_errors(data, cols, 180, 365)

    assert power.diebold_mariano(err(["base"]), err(["base", "news"]))["p"] < 0.001
    assert abs(power.diebold_mariano(err(["base"]), err(["base", "noise"]))["gain"]) < 0.1


def test_power_frame_uses_only_known_values():
    index = pd.date_range("2025-01-01", periods=20).strftime("%Y-%m-%d")
    series = pd.Series(np.arange(20.0), index=index)
    ree = pd.DataFrame({c: series for c in ("demand", "wind", "solar", "nuclear")})
    row = power.frame_for(series, series, series, ree).loc[index[10]]
    assert (row["price_1"], row["gas"], row["demand"]) == (9, 8, 8)


def test_abnormal_return_controls_ignore_the_future():
    index = pd.date_range("2025-01-01", periods=200, freq="B").strftime("%Y-%m-%d")
    rng = np.random.default_rng(0)
    prices = pd.DataFrame({"open": 10 + rng.random(200), "close": 10 + rng.random(200),
                           "volume": rng.integers(1, 100, 200), "dividend": 0.0}, index=index)
    before = equity.frame_for(prices, prices).iloc[150]
    prices.iloc[151:, :2] *= 3
    pd.testing.assert_series_equal(before, equity.frame_for(prices, prices).iloc[150])


def test_holm_only_for_validated():
    results = {"H1": {"validated": True, "L_vs_M": {"p": 0.03}}, "H2": {"validated": False, "L_vs_M": {"p": 0.01}}}
    runner.holm(results)
    assert results["H1"]["L_vs_M"]["p_holm"] == pytest.approx(0.06)
    assert "p_holm" not in results["H2"]["L_vs_M"]


def test_min_detectable_and_omie():
    assert min_detectable_r(730) == pytest.approx(0.104, abs=0.001)
    assert parse_omie("MARGINALPDBC;\n2025;01;10;1;100;98;\n2025;01;10;2;80;80;\n*\n") == 89


def test_exactly_collinear_columns_are_dropped():
    data = panel(2)
    data["copy"] = data["signal"]
    result = equity.contrast(data, [], ["signal", "copy"])
    assert list(result["coef"]) == ["signal"]
