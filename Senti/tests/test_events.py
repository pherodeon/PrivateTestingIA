import numpy as np
import pandas as pd

from senti.events import collect, study


def test_session_after_close_moves_to_next_day():
    sessions = np.array(["2025-03-03", "2025-03-04"])
    assert study.first_session("2025-03-03T12:00:00+00:00", sessions, "IBE.MC") == 0
    assert study.first_session("2025-03-03T17:00:00+00:00", sessions, "IBE.MC") == 1
    assert study.first_session("2025-03-03T20:00:00+00:00", sessions, "NVDA") == 0  # 15:00 en Nueva York
    assert study.first_session("2025-03-02T12:00:00+00:00", sessions, "NVDA") == 0  # domingo


def test_injected_jump_is_measured_with_sign():
    index = pd.date_range("2024-01-01", periods=300, freq="B").strftime("%Y-%m-%d")
    rng = np.random.default_rng(0)
    market = rng.normal(0, 0.01, 300)
    own = market + rng.normal(0, 0.01, 300)
    own[280] -= 0.10
    frames = [pd.DataFrame({"close": 100 * np.cumprod(1 + r)}, index=index) for r in (own, market)]
    ar, sigma = study.abnormal_returns(*frames)
    got = study.measure(ar, sigma, ar.index.get_loc(index[280]), -1)
    assert got["size"] > 4 and got["signed"] > 0.07


def test_headlines_about_price_moves_are_not_candidates():
    assert collect.NOISE.search("Acme shares jump 10% on earnings")
    assert collect.STRONG.search("Acme CEO steps down")
    assert not collect.NOISE.search("Acme CEO steps down")
