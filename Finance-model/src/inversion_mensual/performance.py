"""Rentabilidad mensual de la cartera real, desde el primer movimiento, frente a la referencia.

Usa Dietz modificado: las entradas y salidas de dinero no cuentan como ganancia. Incluye
dividendos netos, comisiones e impuestos apuntados. Los precios son de cierre de mes.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date

import pandas as pd

from .movements import _ORDER, EPS, Movement


@dataclass(frozen=True)
class Point:
    """Cierre de mes. ``portfolio`` y ``benchmark`` acumulan desde el inicio de la cartera."""

    date: pd.Timestamp
    portfolio: float | None  # None antes de que exista la cartera.
    benchmark: float | None
    value: float | None
    closed: bool


@dataclass(frozen=True)
class Performance:
    points: list[Point] = field(default_factory=list)
    start: pd.Timestamp | None = None  # Cierre anterior al primer movimiento.
    closed_months: int = 0
    excluded: list[str] = field(default_factory=list)  # Sin precio: fuera del cálculo.
    stale: list[str] = field(default_factory=list)     # En cartera, con el último precio antiguo.

    def years(self) -> list[dict]:
        """Resultado por año natural. El primero y el último pueden estar incompletos."""
        own = [p for p in self.points if p.portfolio is not None]
        rows = []
        for year in sorted({p.date.year for p in own[1:]}):
            inside = [i for i, p in enumerate(own) if i and p.date.year == year]
            before, last = own[inside[0] - 1], own[inside[-1]]
            row = {"year": year, "value": last.value, "months": len(inside),
                   "closed": last.closed, "complete": len(inside) == 12 and last.closed}
            for name in ("portfolio", "benchmark"):
                a, b = getattr(before, name), getattr(last, name)
                row[name] = None if a is None or b is None or a <= -1 else (1 + b) / (1 + a) - 1
            rows.append(row)
        return rows[::-1]


def _month_end(day: str) -> pd.Timestamp:
    return pd.Timestamp(day) + pd.offsets.MonthEnd(0)


def _adjusted_shares(moves: list[Movement]) -> list[float]:
    """Acciones en unidades de hoy: Yahoo ya ajusta los precios antiguos por splits."""
    factors: dict[str, float] = {}
    out = []
    for m in reversed(moves):
        out.append(m.shares * factors.get(m.ticker, 1.0))
        if m.type == "split":
            factors[m.ticker] = factors.get(m.ticker, 1.0) * m.shares
    return out[::-1]


def compute_performance(movements: Iterable[Movement], close: pd.DataFrame, tri: pd.DataFrame,
                        benchmark: str, asof: date, min_months: int = 24) -> Performance:
    """Serie mensual con al menos ``min_months`` meses cerrados.

    Si la cartera es más joven, los meses anteriores a su inicio solo llevan la referencia.
    ``asof`` es el día de la última descarga: un mes no está cerrado hasta pasar su último día.
    """
    if close.empty:
        return Performance()
    last = close.index.max()
    moves = sorted((m for m in movements if _month_end(m.date) <= last),
                   key=lambda m: (m.date, _ORDER[m.type]))
    if not moves:
        return Performance()

    month = pd.offsets.MonthEnd
    last_price = close.apply(pd.Series.last_valid_index)
    first = min(_month_end(m.date) for m in moves)
    calendar = pd.date_range(min(first - month(1), close.index.min()), last, freq="ME")
    prices = close.reindex(calendar).ffill()

    def priced(m: Movement) -> bool:
        # Una posición inicial ya estaba al cierre anterior; el resto entra durante el mes.
        when = _month_end(m.date) - month(1 if m.type == "inicial" else 0)
        return m.ticker in prices and pd.notna(prices.loc[when, m.ticker])

    excluded = sorted({m.ticker for m in moves if m.ticker and not priced(m)})
    moves = [m for m in moves if m.ticker not in excluded]
    if not any(m.shares and m.type != "split" for m in moves):
        return Performance(excluded=excluded)

    start = min(_month_end(m.date) for m in moves) - month(1)
    by_month: dict[pd.Timestamp, list[tuple[Movement, float]]] = {}
    for m, shares in zip(moves, _adjusted_shares(moves)):
        by_month.setdefault(_month_end(m.date), []).append((m, shares))

    traded = sorted({m.ticker for m in moves if m.ticker})
    table = prices[traded].to_dict("index")
    held: dict[str, float] = {}

    def value_at(t: pd.Timestamp) -> float:
        return sum(n * table[t][k] for k, n in held.items() if n > EPS)

    growth, previous = {start: 1.0}, start
    values: dict[pd.Timestamp, float] = {}
    for t in pd.date_range(start + month(1), last, freq="ME"):
        entries = by_month.get(t, [])
        for m, shares in entries:
            if m.type == "inicial":
                held[m.ticker] = held.get(m.ticker, 0.0) + shares
        opening = value_at(previous)
        values.setdefault(previous, opening)
        net = weighted = paid_in = 0.0
        for m, shares in entries:
            if m.type in ("inicial", "split"):
                continue
            if m.type in ("compra", "alta"):
                held[m.ticker] = held.get(m.ticker, 0.0) + shares
            elif m.type == "venta":
                held[m.ticker] = held.get(m.ticker, 0.0) - shares
            # Un alta no pasa por tu cuenta: entra a precio de mercado, sin ganar ni perder.
            flow = shares * table[t][m.ticker] if m.type == "alta" else -m.cash
            net += flow
            weighted += flow * (t.day - int(m.date[8:10])) / t.day
            paid_in += max(flow, 0.0)
        closing = value_at(t)
        # Si se parte de cero, la base es lo aportado en el mes.
        base = opening + weighted if opening > EPS else paid_in
        change = (closing - opening - net) / base if base > EPS else 0.0
        growth[t] = growth[previous] * (1 + change)
        values[t], previous = closing, t

    last_closed = last if pd.Timestamp(asof) > last else last - month(1)
    closed_months = max(0, (last_closed.year - start.year) * 12 + last_closed.month - start.month)
    index = tri[benchmark].reindex(calendar).ffill() if benchmark in tri else pd.Series(dtype=float)
    base = float(index.get(start, math.nan))

    points = []
    for t in pd.date_range(min(start, last_closed - month(min_months)), last, freq="ME"):
        reference = float(index.get(t, math.nan)) / base - 1
        points.append(Point(t, growth[t] - 1 if t in growth else None,
                            None if math.isnan(reference) else reference, values.get(t),
                            t <= last_closed))
    stale = sorted(k for k, n in held.items() if n > EPS and last_price[k] < last)
    return Performance(points, start, closed_months, excluded, stale)
