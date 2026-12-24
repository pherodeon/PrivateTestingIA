"""Carteras sombra: una por capa, con las mismas reglas de compra que la decisión real."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.optimize import brentq
from scipy.stats import norm

from .config import Config
from .decision import STRATEGIES, Portfolio, apply_decision, decide
from .model import GateResult, ic_table, model_gate
from .pipeline import Prepared


@dataclass(frozen=True)
class ShadowResult:
    history: pd.DataFrame  # date, strategy, value, contribution, monthly_return, cost
    gates: dict[pd.Timestamp, GateResult]


def first_decision_date(prepared: Prepared) -> pd.Timestamp:
    """Primer mes con fundamentales puntuables."""
    return pd.Timestamp(prepared.panel["date"].min())


def run_shadows(prepared: Prepared, cfg: Config, start: pd.Timestamp | None = None) -> ShadowResult:
    start = pd.Timestamp(start) if start is not None else first_decision_date(prepared)
    portfolios = {name: Portfolio() for name in STRATEGIES}
    previous_value = dict.fromkeys(STRATEGIES, 0.0)
    records: list[dict] = []
    gates: dict[pd.Timestamp, GateResult] = {}
    ics = ic_table(prepared.panel, prepared.oos)
    oos_by_date = {d: g.set_index("ticker")["model_pred"] for d, g in prepared.oos.groupby("date")}

    for t, ctx in prepared.contexts.items():
        if t < start:
            continue
        gate = model_gate(ics, t, cfg.model)
        gates[t] = gate
        predictions = oos_by_date.get(t)
        for name in STRATEGIES:
            portfolio = portfolios[name]
            decision = decide(ctx, name, portfolio, cfg, predictions, gate)
            apply_decision(decision, portfolio, ctx)
            value = portfolio.total(ctx.tri)
            # La aportación no es rentabilidad; los costes de comprar sí la reducen.
            base = previous_value[name]
            contribution = cfg.bank.monthly_amount_eur
            monthly_return = (value - contribution) / base - 1 if base > 0 else np.nan
            previous_value[name] = value
            records.append({
                "date": t, "strategy": name, "value": value,
                "contribution": contribution, "monthly_return": monthly_return,
                "cost": sum(o.total - o.notional for o in decision.orders),
                "orders": len(decision.orders),
                "ticker": decision.orders[0].ticker if decision.orders else None,
            })
    return ShadowResult(pd.DataFrame(records), gates)


def xirr_monthly(contributions: pd.Series, final_value: float) -> float:
    """Rentabilidad anual ponderada por dinero para aportaciones mensuales."""
    flows = np.append(-contributions.to_numpy(dtype=float), final_value)
    months = np.arange(len(flows))

    def npv(rate: float) -> float:
        return float(np.sum(flows / (1 + rate) ** (months / 12)))

    try:
        return float(brentq(npv, -0.95, 5.0))
    except ValueError:
        return float("nan")


def months_to_detect(excess_annual: float, tracking_error_annual: float,
                     alpha: float = 0.05, power: float = 0.80) -> float:
    """Meses de datos para detectar un exceso real con el contraste y la potencia dados."""
    if excess_annual <= 0 or tracking_error_annual <= 0:
        return float("inf")
    z = norm.ppf(1 - alpha) + norm.ppf(power)
    return 12 * (z * tracking_error_annual / excess_annual) ** 2


def evaluate(result: ShadowResult, min_months: int = 36) -> pd.DataFrame:
    """Compara cada estrategia con la referencia, corrigiendo por comparaciones múltiples."""
    history = result.history
    returns = history.pivot(index="date", columns="strategy", values="monthly_return")
    benchmark = returns["referencia"]
    contenders = [s for s in STRATEGIES if s != "referencia"]
    threshold = float(norm.ppf(1 - 0.05 / (2 * len(contenders))))

    rows = []
    for name in STRATEGIES:
        group = history.loc[history["strategy"] == name]
        monthly = returns[name].dropna()
        row = {
            "strategy": name, "months": len(monthly),
            "final_value": float(group["value"].iloc[-1]),
            "xirr": xirr_monthly(group["contribution"], float(group["value"].iloc[-1])),
            "twr_annual": float((1 + monthly).prod() ** (12 / len(monthly)) - 1),
            "total_cost": float(group["cost"].sum()),
        }
        if name == "referencia":
            row |= {"excess_annual": 0.0, "tracking_error": 0.0, "tstat": np.nan,
                    "months_needed": np.nan, "verdict": "referencia"}
        else:
            excess = (returns[name] - benchmark).dropna()
            te_monthly = float(excess.std())
            tstat = float(excess.mean() / (te_monthly / np.sqrt(len(excess)))) if te_monthly else 0
            excess_annual = float(excess.mean() * 12)
            te_annual = te_monthly * np.sqrt(12)
            if len(excess) < min_months:
                verdict = "aún sin datos suficientes"
            elif tstat >= threshold:
                verdict = "evidencia a favor"
            elif tstat <= -threshold:
                verdict = "evidencia en contra"
            else:
                verdict = "sin evidencia"
            row |= {"excess_annual": excess_annual, "tracking_error": te_annual, "tstat": tstat,
                    "months_needed": months_to_detect(excess_annual, te_annual),
                    "verdict": verdict}
        rows.append(row)
    return pd.DataFrame(rows).set_index("strategy")


def layer_contribution(result: ShadowResult) -> pd.DataFrame:
    """Aporte marginal de cada capa frente a fundamentales solos."""
    returns = result.history.pivot(index="date", columns="strategy", values="monthly_return")
    rows = []
    for name, label in [("fund+macro", "macro"), ("fund+sentimiento", "sentimiento"),
                        ("fund+modelo", "modelo")]:
        difference = (returns[name] - returns["fundamentales"]).dropna()
        std = float(difference.std())
        rows.append({
            "layer": label, "excess_annual": float(difference.mean() * 12),
            "tstat": float(difference.mean() / (std / np.sqrt(len(difference)))) if std else 0.0,
            "same_pick_share": _same_pick_share(result.history, name),
        })
    return pd.DataFrame(rows).set_index("layer")


def _same_pick_share(history: pd.DataFrame, name: str) -> float:
    picks = history.pivot(index="date", columns="strategy", values="ticker")
    return float((picks[name] == picks["fundamentales"]).mean())
