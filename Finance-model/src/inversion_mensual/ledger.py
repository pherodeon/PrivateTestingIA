"""Registro inmutable: diario previo, propuesta, ejecución y foto de los datos.

Cada evento incluye el hash del anterior. Editar el pasado rompe la cadena, y
``verify`` lo detecta. Esto protege frente a uno mismo, no frente a un atacante.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, is_dataclass
from pathlib import Path
from typing import Any

import pandas as pd

from .data import DataBundle
from .decision import Decision

GENESIS = "0" * 64
EMOTIONS = ("calma", "miedo", "euforia", "aburrimiento", "duda", "urgencia")


class LedgerError(RuntimeError):
    """Violación de las reglas del registro."""


def _digest(payload: dict[str, Any]) -> str:
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
    ).hexdigest()


class Ledger:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def events(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        with self.path.open(encoding="utf-8") as handle:
            return [json.loads(line) for line in handle if line.strip()]

    def _append(self, kind: str, month: str, data: dict[str, Any]) -> dict[str, Any]:
        previous = self.events()
        event = {
            "seq": len(previous), "kind": kind, "month": month, "data": data,
            "recorded_at": pd.Timestamp.now(tz="UTC").isoformat(),
            "prev_hash": previous[-1]["hash"] if previous else GENESIS,
        }
        event["hash"] = _digest(event)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(event, ensure_ascii=False, default=str) + "\n")
        return event

    def verify(self) -> None:
        previous_hash = GENESIS
        for index, event in enumerate(self.events()):
            body = {k: v for k, v in event.items() if k != "hash"}
            if event["seq"] != index or event["prev_hash"] != previous_hash:
                raise LedgerError(f"Cadena rota en el evento {index}")
            if _digest(body) != event["hash"]:
                raise LedgerError(f"Evento {index} alterado")
            previous_hash = event["hash"]

    def find(self, kind: str, month: str) -> dict[str, Any] | None:
        return next((e for e in self.events() if e["kind"] == kind and e["month"] == month), None)

    def add_journal(self, month: str, ticker: str, emotion: str, conviction: int,
                    note: str = "") -> dict[str, Any]:
        """Registra tu intuición. Solo se admite antes de ver la propuesta del mes."""
        if emotion not in EMOTIONS:
            raise LedgerError(f"Emoción no válida. Opciones: {', '.join(EMOTIONS)}")
        if not 1 <= conviction <= 5:
            raise LedgerError("La convicción va de 1 a 5")
        if self.find("proposal", month):
            raise LedgerError(f"Ya hay propuesta para {month}: el diario debe ser previo")
        if self.find("journal", month):
            raise LedgerError(f"Ya hay diario para {month}")
        return self._append("journal", month, {"ticker": ticker, "emotion": emotion,
                                               "conviction": conviction, "note": note})

    def add_proposal(self, month: str, decision: Decision, snapshot_hash: str,
                     forced_without_journal: bool = False) -> dict[str, Any]:
        if self.find("proposal", month):
            raise LedgerError(f"Ya existe propuesta para {month}: no se puede rehacer")
        if not self.find("journal", month) and not forced_without_journal:
            raise LedgerError(f"Falta el diario de {month}. Regístralo antes de ver la propuesta")
        return self._append("proposal", month, {
            **decision_record(decision), "snapshot_hash": snapshot_hash,
            "forced_without_journal": forced_without_journal,
        })

    def add_execution(self, month: str, ticker: str, shares: float, price: float,
                      fee: float, tax: float = 0.0) -> dict[str, Any]:
        proposal = self.find("proposal", month)
        if proposal is None:
            raise LedgerError(f"No hay propuesta para {month}")
        proposed = [o["ticker"] for o in proposal["data"]["orders"]]
        return self._append("execution", month, {
            "ticker": ticker, "shares": shares, "price": price, "fee": fee, "tax": tax,
            "override": ticker not in proposed,
        })

    def holdings(self) -> dict[str, float]:
        """Acciones compradas a través del registro."""
        shares: dict[str, float] = {}
        for event in self.events():
            if event["kind"] == "execution":
                ticker = event["data"]["ticker"]
                shares[ticker] = shares.get(ticker, 0.0) + float(event["data"]["shares"])
        return shares


def decision_record(decision: Decision) -> dict[str, Any]:
    gate = asdict(decision.gate) if is_dataclass(decision.gate) else None
    return {
        "date": decision.date.date().isoformat(), "strategy": decision.strategy,
        "budget": decision.budget,
        "orders": [asdict(o) for o in decision.orders],
        "regime": decision.regime.label, "mood": decision.mood.label,
        "quality_tilt": decision.quality_tilt, "gate": gate,
        "warnings": list(decision.warnings),
    }


def snapshot_bundle(view: DataBundle, directory: str | Path, month: str) -> str:
    """Guarda lo que se sabía al decidir y devuelve el hash del manifiesto."""
    target = Path(directory) / month
    target.mkdir(parents=True, exist_ok=True)
    manifest: dict[str, str] = {}
    for table in ("universe", "prices", "fundamentals", "macro", "news", "corporate"):
        path = target / f"{table}.parquet"
        getattr(view, table).to_parquet(path, index=False)
        manifest[table] = hashlib.sha256(path.read_bytes()).hexdigest()
    (target / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8"
    )
    return _digest(manifest)


def _forward(tri: pd.DataFrame, ticker: str, start: pd.Timestamp, end: pd.Timestamp) -> float:
    if ticker not in tri:
        return float("nan")
    return float(tri.loc[end, ticker] / tri.loc[start, ticker] - 1)


def journal_scorecard(ledger: Ledger, tri: pd.DataFrame, benchmark: str,
                      horizon: int = 12) -> pd.DataFrame:
    """Compara, por mes, tu intuición, la propuesta y la referencia a 12 meses vista."""
    tri = tri.ffill()
    rows = []
    for journal in (e for e in ledger.events() if e["kind"] == "journal"):
        month = journal["month"]
        proposal = ledger.find("proposal", month)
        if proposal is None or not proposal["data"]["orders"]:
            continue
        t = pd.Timestamp(month) + pd.offsets.MonthEnd(0)
        end = t + pd.offsets.MonthEnd(horizon)
        if t not in tri.index or end not in tri.index:
            continue
        rows.append({
            "month": month, "emotion": journal["data"]["emotion"],
            "conviction": journal["data"]["conviction"],
            "intuition": journal["data"]["ticker"],
            "intuition_return": _forward(tri, journal["data"]["ticker"], t, end),
            "proposal": proposal["data"]["orders"][0]["ticker"],
            "proposal_return": _forward(tri, proposal["data"]["orders"][0]["ticker"], t, end),
            "benchmark_return": _forward(tri, benchmark, t, end),
        })
    return pd.DataFrame(rows)
