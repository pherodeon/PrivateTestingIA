"""Importa el Excel «Movimientos de la Cartera» del Bróker NARANJA de ING.

- El importe total del Excel manda: el efecto en cuenta de cada apunte es siempre ese.
- En valores en euros, los gastos son la diferencia entre el importe y títulos × precio.
  En otras divisas no se conoce el cambio: el precio guardado es importe / títulos, con todo
  incluido.
- El Excel no trae lo que ya tenías antes de su primera fila. Se deduce de los títulos que
  figuran en los dividendos y se guarda como posición inicial con coste desconocido.
- Se puede repetir: lo que ya está en el registro se omite.
"""

from __future__ import annotations

import csv
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from .ledger import Ledger
from .movements import (
    KINDS,
    TICKER,
    Book,
    Movement,
    MovementError,
    build,
    compute_book,
    parse_number,
)

OPERATIONS = {"COMPRA": "compra", "VENTA": "venta", "DIVIDENDO": "dividendo",
              "ALTA TITULAR": "alta"}
HEADERS = {"FECHA": "date", "OPERACION": "operation", "VALOR": "name", "MERCADO": "market",
           "TITULOS": "shares", "PRECIO EN DIVISA ORIGEN": "price", "IMPORTE TOTAL (€)": "total"}
EURO_SUFFIXES = (".MC", ".DE", ".F", ".PA", ".AS", ".BR", ".MI", ".LS", ".HE", ".VI", ".IR")
SIGN = {"compra": 1, "alta": 1, "inicial": 1, "venta": -1}


@dataclass(frozen=True)
class Row:
    line: int
    date: date
    type: str
    ticker: str
    name: str
    shares: float
    price: float
    total: float


@dataclass
class ImportPlan:
    new: list[Movement]
    skipped: int
    book: Book
    warnings: list[str] = field(default_factory=list)


def _clean(text: Any) -> str:
    """Mayúsculas, sin tildes y con espacios simples."""
    plain = unicodedata.normalize("NFD", str(text or ""))
    return " ".join("".join(c for c in plain if unicodedata.category(c) != "Mn").upper().split())


def read_names(path: Path) -> dict[str, str]:
    """Equivalencias ``valor;ticker`` entre el nombre que usa ING y el ticker de Yahoo."""
    if not path.exists():
        raise MovementError(f"Falta {path.name}, con las equivalencias entre ING y Yahoo")
    with path.open(encoding="utf-8-sig", newline="") as handle:
        rows = csv.DictReader((x for x in handle if not x.startswith("#")), delimiter=";")
        names = {_clean(r["valor"]): (r["ticker"] or "").strip().upper() for r in rows}
    bad = [n for n, t in names.items() if not TICKER.fullmatch(t)]
    if bad:
        raise MovementError(f"{path.name}: ticker no válido para {', '.join(bad)}")
    return names


def _date(value: Any) -> date:
    if isinstance(value, datetime):
        return value.date()
    return datetime.strptime(str(value).strip(), "%d/%m/%Y").date()


def read_rows(path: Path, names: dict[str, str]) -> list[Row]:
    """Lee las filas del Excel de la más antigua a la más reciente."""
    import openpyxl

    if path.suffix.lower() != ".xlsx":
        raise MovementError("Solo se admite .xlsx. Si es un .xls, ábrelo y guárdalo como .xlsx")
    book = openpyxl.load_workbook(path, data_only=True)
    try:
        cells = [list(r) for r in book.worksheets[0].iter_rows(values_only=True)]
    finally:
        book.close()
    for top, line in enumerate(cells):
        columns = {HEADERS[_clean(c)]: i for i, c in enumerate(line) if _clean(c) in HEADERS}
        if len(columns) == len(HEADERS):
            break
    else:
        raise MovementError("No encuentro la tabla de movimientos de ING en este Excel")

    rows, unknown_ops, unknown_names = [], set(), set()
    for number, line in enumerate(cells[top + 1:], start=top + 2):
        raw = {key: line[i] for key, i in columns.items()}
        if raw["date"] is None:
            continue
        kind, ticker = OPERATIONS.get(_clean(raw["operation"])), names.get(_clean(raw["name"]))
        if kind is None:
            unknown_ops.add(f"{raw['operation']} (fila {number})")
        if ticker is None:
            unknown_names.add(str(raw["name"]))
        if kind is None or ticker is None:
            continue
        try:
            rows.append(Row(number, _date(raw["date"]), kind, ticker, str(raw["name"]),
                            *(parse_number(raw[k], k) for k in ("shares", "price", "total"))))
        except ValueError as error:
            raise MovementError(f"Fila {number}: {error}") from None
    if unknown_names:
        raise MovementError("Valores sin ticker: " + ", ".join(sorted(unknown_names)) +
                            ". Añádelos a valores_ing.csv y repite")
    if unknown_ops:
        raise MovementError("Operaciones que no sé interpretar: " + ", ".join(sorted(unknown_ops)))
    if not rows:
        raise MovementError("El Excel no contiene movimientos")
    return sorted(rows, key=lambda r: (r.date, -r.line))  # ING pone lo más reciente arriba.


def to_movement(row: Row) -> Movement:
    raw: dict[str, Any] = {"type": row.type, "date": row.date.isoformat(), "ticker": row.ticker,
                           "shares": row.shares, "note": "ING"}
    gross = row.shares * row.price
    euro = row.ticker.endswith(EURO_SUFFIXES)
    origin = f"{row.price:g}".replace(".", ",")
    if row.type in ("compra", "venta"):
        costs = round((row.total - gross) * SIGN[row.type], 4)
        if euro and costs >= 0:
            raw |= {"price": row.price, "fee": costs}
        else:
            raw |= {"price": row.total / row.shares if row.shares else 0,
                    "note": f"ING. En origen, {origin}; el precio "
                            "en euros incluye gastos y cambio"}
    elif row.type == "dividendo":
        withheld = round(gross - row.total, 4)
        if euro and withheld >= 0:
            raw |= {"amount": round(gross, 4), "tax": withheld}
        else:
            raw |= {"amount": row.total,
                    "note": f"ING. Importe neto; {origin} por acción en origen"}
    elif row.type == "alta" and row.price > 0:
        raw["price"] = row.price
    try:
        return build(raw)
    except MovementError as error:
        raise MovementError(f"Fila {row.line} ({row.name}): {error}") from None


def opening_shares(rows: list[Row]) -> tuple[dict[str, float], list[str]]:
    """Acciones anteriores a la primera fila y descuadres con los títulos de los dividendos."""
    opening, warnings = {}, []
    for ticker in dict.fromkeys(r.ticker for r in rows):
        running, lowest = 0.0, 0.0
        checks: list[tuple[Row, float]] = []
        for row in (r for r in rows if r.ticker == ticker):
            if row.type == "dividendo":
                checks.append((row, running))
            else:
                running += SIGN[row.type] * row.shares
                lowest = min(lowest, running)
        first = checks[0][0].shares - checks[0][1] if checks else 0.0
        opening[ticker] = max(first, -lowest, 0.0)
        for row, moved in checks:
            if abs(opening[ticker] + moved - row.shares) > 1e-6:
                warnings.append(
                    f"{ticker}: el dividendo del {row.date:%d/%m/%Y} es de {row.shares:g} títulos y "
                    f"los movimientos dan {opening[ticker] + moved:g}")
    return opening, warnings


def _key(m: Movement) -> tuple:
    """Identifica un apunte sin el precio, que puedes haber completado después."""
    if m.type == "dividendo":
        return m.date, m.type, m.ticker, round(m.cash, 2)
    return m.date, m.type, m.ticker, m.shares


def plan_import(path: Path, names: dict[str, str], ledger: Ledger) -> ImportPlan:
    """Calcula qué falta en el registro. No escribe nada."""
    rows = read_rows(path, names)
    current = [m for _, m in ledger.movements()]
    pending = Counter(_key(m) for m in current)
    new, skipped = [], 0
    for movement in map(to_movement, rows):
        if pending[_key(movement)] > 0:
            pending[_key(movement)] -= 1
            skipped += 1
        else:
            new.append(movement)

    opening, warnings = opening_shares(rows)
    before = (rows[0].date - timedelta(days=1)).isoformat()
    held = compute_book(current, before).shares()
    initial = []
    for ticker, shares in opening.items():
        missing = shares - held.get(ticker, 0.0)
        if missing > 1e-6:
            if any(m.ticker == ticker and m.type == "inicial" for m in current):
                raise MovementError(
                    f"{ticker}: ya apuntaste una posición inicial, pero antes del {before} faltan "
                    f"{missing:g} acciones. Anúlala en la web y repite la importación")
            initial.append(Movement(before, "inicial", ticker, missing,
                                    note="Deducida. Falta el coste"))
    new = initial + new
    return ImportPlan(new, skipped, compute_book(current + new), warnings)


def summary(plan: ImportPlan) -> str:
    lines = [f"Movimientos nuevos: {len(plan.new)}. Ya estaban: {plan.skipped}.", ""]
    for m in plan.new:
        what = f"{m.shares:g} × {m.ticker}" if m.shares else m.ticker
        cash = f"{m.cash:+.2f} €" if m.cash else "sin coste conocido" if not m.price else ""
        lines.append(f"  {m.date}  {KINDS[m.type]:<20} {what:<16} {cash:>18}")
    lines += ["", "Cartera resultante:"]
    lines += [f"  {t:<10} {n:g}" for t, n in sorted(plan.book.shares().items())]
    lines += [f"AVISO: {w}" for w in plan.warnings]
    return "\n".join(lines)
