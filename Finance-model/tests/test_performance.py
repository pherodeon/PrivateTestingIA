"""Rentabilidad de la cartera real a lo largo del tiempo."""

from datetime import date

import pandas as pd
import pytest

from inversion_mensual.movements import Movement
from inversion_mensual.performance import compute_performance

ASOF = date(2025, 5, 1)


def prices(**changes):
    """De enero de 2022 a abril de 2025: planos salvo los últimos cuatro meses."""
    index = pd.date_range("2022-01-31", "2025-04-30", freq="ME")
    frame = pd.DataFrame({"AAA": 10.0, "BBB": 20.0, "ETF": 100.0}, index=index)
    for ticker, values in changes.items():
        frame.loc[index[-len(values):], ticker] = values
    return frame


def run(moves, frame, asof=ASOF, **kwargs):
    return compute_performance(moves, frame, frame, "ETF", asof, **kwargs)


def test_contributions_are_not_gains():
    frame = prices(AAA=[11, 11, 11, 11], ETF=[100, 100, 100, 105])
    result = run([Movement("2025-01-07", "inicial", "AAA", 10),
                  Movement("2025-02-10", "compra", "AAA", 90, 11),
                  Movement("2025-03-10", "venta", "AAA", 50, 11)], frame)
    assert result.start == pd.Timestamp("2024-12-31")
    last = result.points[-1]
    assert last.portfolio == pytest.approx(0.10) and last.benchmark == pytest.approx(0.05)
    assert last.value == pytest.approx(550)


def test_dividends_fees_and_transfers():
    result = run([Movement("2025-01-07", "inicial", "AAA", 10),
                  Movement("2025-01-31", "dividendo", "AAA", amount=5, tax=1),
                  Movement("2025-02-28", "comision", amount=2),
                  Movement("2025-03-31", "alta", "BBB", 5)], prices())
    own = [p.portfolio for p in result.points if p.portfolio is not None]
    assert own == pytest.approx([0, 0.04, 1.04 * 0.98 - 1, 1.04 * 0.98 - 1, 1.04 * 0.98 - 1])


def test_split_uses_adjusted_prices():
    result = run([Movement("2025-01-07", "inicial", "AAA", 10),
                  Movement("2025-02-10", "split", "AAA", 2)], prices())
    assert result.points[-1].portfolio == pytest.approx(0)
    assert [p.value for p in result.points[-5:]] == pytest.approx([200] * 5)


def test_window_has_two_closed_years():
    young = [Movement("2025-01-07", "inicial", "AAA", 10)]
    result = run(young, prices())
    assert result.closed_months == 4 and sum(p.closed for p in result.points) == 25
    assert result.points[0].portfolio is None and result.points[0].benchmark is not None
    # Con abril sin cerrar, la ventana retrocede un mes más.
    partial = run(young, prices(), date(2025, 4, 20))
    assert partial.closed_months == 3 and not partial.points[-1].closed
    assert sum(p.closed for p in partial.points) == 25
    old = run([Movement("2022-03-07", "inicial", "AAA", 10)], prices())
    assert old.points[0].date == old.start == pd.Timestamp("2022-02-28")


def test_missing_and_stale_prices():
    frame = prices(AAA=[11, 12, float("nan"), float("nan")])
    result = run([Movement("2024-01-07", "compra", "NADA", 10, 5),
                  Movement("2025-01-07", "inicial", "AAA", 10)], frame)
    assert result.excluded == ["NADA"] and result.stale == ["AAA"]
    assert result.start == pd.Timestamp("2024-12-31")
    assert result.points[-1].portfolio == pytest.approx(0.2)


def test_starting_and_ending_empty():
    result = run([Movement("2025-01-31", "compra", "AAA", 10, 10, fee=2),
                  Movement("2025-02-10", "venta", "AAA", 10, 10)], prices())
    assert result.points[-1].portfolio == pytest.approx(-2 / 102)
    assert result.points[-1].value == 0
    assert run([], prices()).points == []
    assert compute_performance([], pd.DataFrame(), pd.DataFrame(), "ETF", ASOF).points == []


def test_years_chain_to_the_total():
    frame = prices(AAA=[11, 12, 12, 15], ETF=[100, 100, 100, 110])
    result = run([Movement("2023-06-07", "inicial", "AAA", 10)], frame)
    years = result.years()
    assert [(y["year"], y["months"], y["complete"]) for y in years] == [
        (2025, 4, False), (2024, 12, True), (2023, 7, False)]
    assert years[0]["portfolio"] == pytest.approx(0.5)
    assert years[0]["benchmark"] == pytest.approx(0.1)
