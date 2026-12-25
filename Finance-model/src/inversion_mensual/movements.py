"""Movimientos de la cartera: validación, posiciones y resultado realizado (FIFO).

Aquí solo hay cálculo. Quien guarda es ``ledger.py``: un movimiento no se edita ni se borra,
se anula con otro evento, y así la cadena de hashes sigue siendo verificable.
Todos los importes van en euros.
"""

from __future__ import annotations

import csv
import io
import math
import re
from collections import deque
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
from datetime import date
from typing import Any

KINDS: dict[str, str] = {
    "compra": "Compra",
    "venta": "Venta",
    "dividendo": "Dividendo",
    "inicial": "Posición inicial",
    "alta": "Entrada de acciones",
    "comision": "Comisión",
    "split": "Split",
}
TRADES = ("compra", "venta", "inicial", "alta")
COST_OPTIONAL = ("inicial", "alta")  # Con precio cero, el coste es desconocido.
CSV_COLUMNS = ["fecha", "tipo", "ticker", "acciones", "precio", "importe", "comision",
               "impuesto", "nota"]
EPS = 1e-9
TICKER = re.compile(r"[A-Z0-9][A-Z0-9.\-=^]{0,19}")


class MovementError(ValueError):
    """El movimiento no es válido o deja la cartera en un estado imposible."""


@dataclass(frozen=True)
class Movement:
    """``shares`` es la proporción en un split; ``amount``, el bruto de dividendo o comisión."""

    date: str
    type: str
    ticker: str = ""
    shares: float = 0.0
    price: float = 0.0
    amount: float = 0.0
    fee: float = 0.0
    tax: float = 0.0
    note: str = ""

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)

    @property
    def cash(self) -> float:
        """Efecto en tu cuenta: negativo si pagas, positivo si cobras."""
        gross = self.shares * self.price
        if self.type == "compra":
            return -(gross + self.fee + self.tax)
        if self.type == "venta":
            return gross - self.fee - self.tax
        if self.type == "dividendo":
            return self.amount - self.fee - self.tax
        if self.type == "comision":
            return -self.amount
        return 0.0


def parse_number(text: str | float | None, name: str = "número") -> float:
    """Acepta ``1234.56``, ``1234,56`` y ``1.234,56``. Un punto solo es decimal."""
    if text is None:
        return 0.0
    raw = re.sub(r"[\s€\u00a0]", "", str(text))
    if not raw:
        return 0.0
    if "," in raw and "." in raw:
        thousands = "." if raw.rfind(",") > raw.rfind(".") else ","
        raw = raw.replace(thousands, "")
    raw = raw.replace(",", ".")
    try:
        value = float(raw)
    except ValueError:
        raise MovementError(f"{name}: «{text}» no es un número") from None
    if not math.isfinite(value):
        raise MovementError(f"{name}: «{text}» no es un número")
    return value


def build(raw: dict[str, Any], today: date | None = None) -> Movement:
    """Convierte la entrada de un formulario o CSV en un movimiento válido."""
    kind = str(raw.get("type") or "").strip().lower()
    if kind not in KINDS:
        raise MovementError(f"Tipo no válido: «{kind}». Opciones: {', '.join(KINDS)}")
    try:
        when = date.fromisoformat(str(raw.get("date") or "").strip())
    except ValueError:
        raise MovementError("Fecha no válida: usa AAAA-MM-DD") from None
    if when > (today or date.today()):
        raise MovementError("La fecha no puede ser futura")

    ticker = str(raw.get("ticker") or "").strip().upper()
    if not ticker and kind != "comision":
        raise MovementError("Falta el ticker")
    if ticker and not TICKER.fullmatch(ticker):
        raise MovementError(f"Ticker no válido: «{ticker}». Usa el de Yahoo, como SAN.MC")

    names = {"shares": "acciones", "price": "precio", "amount": "importe", "fee": "comisión",
             "tax": "impuesto"}
    n = {key: parse_number(raw.get(key), label) for key, label in names.items()}
    for key, label in names.items():
        if n[key] < 0:
            raise MovementError(f"{label.capitalize()}: no puede ser negativo")

    if kind in TRADES:
        n["amount"] = 0.0
        if n["shares"] <= 0 or (n["price"] <= 0 and kind not in COST_OPTIONAL):
            raise MovementError("Indica acciones y precio mayores que cero")
    elif kind == "split":
        n |= {"price": 0.0, "amount": 0.0, "fee": 0.0, "tax": 0.0}
        if n["shares"] <= 0 or n["shares"] == 1:
            raise MovementError("Proporción del split: 2 si cada acción pasa a ser dos")
    else:
        n |= {"shares": 0.0, "price": 0.0}
        if n["amount"] <= 0:
            raise MovementError("Indica un importe mayor que cero")
        if kind == "comision":
            n |= {"fee": 0.0, "tax": 0.0}
    note = str(raw.get("note") or "").strip()[:500]
    return Movement(date=when.isoformat(), type=kind, ticker=ticker, note=note, **n)


@dataclass
class Position:
    ticker: str
    # [acciones, coste por acción]; el coste es NaN si no se conoce.
    lots: deque = field(default_factory=deque)

    @property
    def shares(self) -> float:
        return sum(lot[0] for lot in self.lots)

    @property
    def cost(self) -> float:
        return sum(lot[0] * lot[1] for lot in self.lots)


@dataclass
class Book:
    positions: dict[str, Position]
    realized: dict[int, float]   # Por año, ventas FIFO con comisiones e impuestos.
    dividends: dict[int, float]  # Por año, bruto.
    fees: dict[int, float]       # Por año, comisiones de operar y de custodia.
    uncosted: dict[int, float]   # Por año, ventas de acciones cuyo coste no se conoce.

    def shares(self) -> dict[str, float]:
        return {k: p.shares for k, p in self.positions.items() if p.shares > EPS}


# El mismo día se aplican antes las entradas que las salidas.
_ORDER = {"inicial": 0, "alta": 0, "split": 1, "compra": 2, "venta": 3, "dividendo": 4, "comision": 5}


def compute_book(movements: Iterable[Movement], until: str | None = None) -> Book:
    """Reproduce los movimientos por fecha. Falla si se venden acciones que no había."""
    book = Book({}, {}, {}, {}, {})
    for m in sorted(movements, key=lambda x: (x.date, _ORDER[x.type])):
        if until is not None and m.date > until:
            break
        year = int(m.date[:4])
        paid = m.fee + (m.amount if m.type == "comision" else 0.0)
        if paid:
            book.fees[year] = book.fees.get(year, 0.0) + paid
        if m.type == "comision":
            continue
        if m.type == "dividendo":
            book.dividends[year] = book.dividends.get(year, 0.0) + m.amount
            continue
        position = book.positions.setdefault(m.ticker, Position(m.ticker))
        if m.type in ("compra", *COST_OPTIONAL):
            total = m.shares * m.price + m.fee + m.tax if m.price else math.nan
            position.lots.append([m.shares, total / m.shares])
        elif m.type == "split":
            if position.shares <= EPS:
                raise MovementError(f"{m.date}: split de {m.ticker} sin tener acciones")
            for lot in position.lots:
                lot[0], lot[1] = lot[0] * m.shares, lot[1] / m.shares
        else:
            held = position.shares
            if m.shares > held + 1e-6:
                raise MovementError(
                    f"{m.date}: vendes {m.shares:g} de {m.ticker} y solo había {held:g}")
            left, cost = min(m.shares, held), 0.0
            while left > EPS and position.lots:
                lot = position.lots[0]
                used = min(lot[0], left)
                cost += used * lot[1]
                lot[0] -= used
                left -= used
                if lot[0] <= EPS:
                    position.lots.popleft()
            if math.isnan(cost):
                book.uncosted[year] = book.uncosted.get(year, 0.0) + m.cash
            else:
                book.realized[year] = book.realized.get(year, 0.0) + m.cash - cost
    return book


def quarter_trades(movements: Iterable[Movement], today: date) -> int:
    """Compraventas del trimestre natural, que es lo que mira ING para la custodia."""
    first = date(today.year, 3 * ((today.month - 1) // 3) + 1, 1).isoformat()
    return sum(m.type in ("compra", "venta") and first <= m.date <= today.isoformat()
               for m in movements)


def to_csv(movements: Iterable[Movement]) -> str:
    out = io.StringIO()
    writer = csv.writer(out, delimiter=";", lineterminator="\r\n")
    writer.writerow(CSV_COLUMNS)

    def num(x: float) -> str:
        return format(x, ".10g").replace(".", ",") if x else ""

    for m in movements:
        # Una nota que empiece por = + - @ no debe ejecutarse como fórmula en Excel.
        note = "'" + m.note if m.note[:1] in ("=", "+", "-", "@") else m.note
        writer.writerow([m.date, m.type, m.ticker, num(m.shares), num(m.price), num(m.amount),
                         num(m.fee), num(m.tax), note])
    return out.getvalue()


def from_csv(text: str, today: date | None = None) -> list[Movement]:
    """Lee el formato de ``to_csv``. Admite ``;`` o ``,`` como separador y fechas dd/mm/aaaa."""
    text = text.lstrip("\ufeff")
    header = text.split("\n", 1)[0]
    reader = csv.DictReader(io.StringIO(text), delimiter=";" if ";" in header else ",")
    columns = {(c or "").strip().lower(): c for c in reader.fieldnames or []}
    missing = [c for c in ("fecha", "tipo") if c not in columns]
    if missing:
        raise MovementError(f"Faltan columnas en el CSV: {', '.join(missing)}")
    keys = dict(zip(CSV_COLUMNS, ["date", "type", "ticker", "shares", "price", "amount", "fee",
                                  "tax", "note"]))
    out = []
    for number, row in enumerate(reader, start=2):
        if not any((v or "").strip() for v in row.values() if isinstance(v, str)):
            continue
        raw = {key: row.get(columns[name]) for name, key in keys.items() if name in columns}
        spanish = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", (raw["date"] or "").strip())
        if spanish:
            day, month, year = spanish.groups()
            raw["date"] = f"{year}-{int(month):02d}-{int(day):02d}"
        try:
            out.append(build(raw, today))
        except MovementError as error:
            raise MovementError(f"Línea {number}: {error}") from None
    if not out:
        raise MovementError("El CSV no contiene movimientos")
    return out
