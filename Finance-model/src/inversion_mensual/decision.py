"""Capa de decisión: de señales a órdenes con acciones enteras, costes y límites."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .config import BankConfig, Config, RulesConfig
from .data import DataBundle, monthly_matrix, robust_z
from .fundamentals import compute_metrics, score_fundamentals
from .macro import Regime, classify_regime
from .model import GateResult
from .sentiment import MarketMood, asset_sentiment, market_mood

MAX_TOTAL_TILT = 0.25


@dataclass(frozen=True)
class Layers:
    macro: bool = False
    sentiment: bool = False
    model: bool = False
    benchmark_only: bool = False


STRATEGIES: dict[str, Layers] = {
    "referencia": Layers(benchmark_only=True),
    "fundamentales": Layers(),
    "fund+macro": Layers(macro=True),
    "fund+sentimiento": Layers(sentiment=True),
    "fund+modelo": Layers(model=True),
    "completo": Layers(macro=True, sentiment=True, model=True),
}


@dataclass
class Portfolio:
    """Posiciones en unidades del índice de retorno total, que recogen los dividendos."""

    units: dict[str, float] = field(default_factory=dict)
    cash: float = 0.0

    def values(self, tri: pd.Series) -> pd.Series:
        if not self.units:
            return pd.Series(dtype=float)
        tickers = list(self.units)
        return pd.Series(self.units).reindex(tickers) * tri.reindex(tickers)

    def total(self, tri: pd.Series) -> float:
        return float(self.values(tri).sum()) + self.cash

    @classmethod
    def from_shares(cls, shares: dict[str, float], close: pd.Series, tri: pd.Series,
                    cash: float = 0.0) -> Portfolio:
        units = {k: n * float(close[k]) / float(tri[k]) for k, n in shares.items() if n}
        return cls(units=units, cash=cash)


@dataclass(frozen=True)
class MonthContext:
    """Todo lo observable en una fecha. Se calcula una vez y lo comparten las estrategias."""

    date: pd.Timestamp
    universe: pd.DataFrame
    close: pd.Series
    tri: pd.Series
    metrics: pd.DataFrame
    regime: Regime
    mood: MarketMood
    sentiment: pd.DataFrame


def build_context(view: DataBundle, t: pd.Timestamp, cfg: Config) -> MonthContext:
    close = monthly_matrix(view.prices, "close")
    tri = monthly_matrix(view.prices, "tri").ffill()
    return MonthContext(
        date=pd.Timestamp(t),
        universe=view.universe.set_index("ticker"),
        close=close.iloc[-1],
        tri=tri.iloc[-1],
        metrics=compute_metrics(view, t, cfg.fundamentals),
        regime=classify_regime(view, cfg.macro),
        mood=market_mood(view, cfg.sentiment),
        sentiment=asset_sentiment(view, cfg.sentiment),
    )


@dataclass(frozen=True)
class Order:
    ticker: str
    shares: int
    price: float
    notional: float
    fee: float
    tax: float
    total: float
    reason: str

    @property
    def cost_pct(self) -> float:
        return (self.total - self.notional) / self.notional if self.notional else 0.0


@dataclass(frozen=True)
class Decision:
    date: pd.Timestamp
    strategy: str
    budget: float
    orders: tuple[Order, ...]
    ranking: pd.DataFrame
    regime: Regime
    mood: MarketMood
    quality_tilt: float
    gate: GateResult | None
    warnings: tuple[str, ...]

    @property
    def spent(self) -> float:
        return sum(o.total for o in self.orders)


def order_cost(notional: float, tax_rate: float, bank: BankConfig) -> tuple[float, float]:
    fee = max(bank.fee_min_eur, bank.fee_fixed_eur + bank.fee_pct * notional)
    return fee, notional * tax_rate


def size_order(budget: float, close: float, tax_rate: float, bank: BankConfig) -> Order | None:
    """Mayor número de acciones enteras que cabe en el presupuesto, con todos los costes."""
    if not np.isfinite(close) or close <= 0:
        return None
    price = close * (1 + bank.slippage_bps / 10_000)
    shares = int(budget // price)
    while shares > 0:
        notional = shares * price
        fee, tax = order_cost(notional, tax_rate, bank)
        total = notional + fee + tax
        if total <= budget + 1e-9:
            return Order("", shares, price, notional, fee, tax, total, "")
        shares -= 1
    return None


def _tax_rate(ticker: str, ctx: MonthContext, rules: RulesConfig) -> float:
    meta = ctx.universe.loc[ticker]
    if meta["asset_type"] != "stock":
        return 0.0  # Los ETF UCITS no pagan estos impuestos sobre transacciones.
    return rules.transaction_tax.get(meta["country"], 0.0)


@dataclass(frozen=True)
class _Exposure:
    """Exposición actual, calculada una vez por decisión."""

    base: float
    by_asset: dict[str, float]
    by_sector: dict[str, float]


def _exposure(ctx: MonthContext, portfolio: Portfolio) -> _Exposure:
    values = portfolio.values(ctx.tri)
    known = values.index.intersection(ctx.universe.index)
    sectors = values[known].groupby(ctx.universe.loc[known, "sector"]).sum()
    return _Exposure(portfolio.total(ctx.tri), values.to_dict(), sectors.to_dict())


def _breaches_caps(ticker: str, sector: str, amount: float, exposure: _Exposure,
                   rules: RulesConfig) -> str | None:
    """Comprueba límites tras comprar, sobre una base mínima para no bloquear al principio."""
    base = max(exposure.base + amount, rules.caps_floor_eur)
    if (exposure.by_asset.get(ticker, 0.0) + amount) / base > rules.max_asset_weight:
        return "límite por activo"
    cap = rules.sector_caps.get(sector, rules.default_sector_cap)
    if (exposure.by_sector.get(sector, 0.0) + amount) / base > cap:
        return f"límite sectorial ({sector})"
    return None


def _score_table(
    ctx: MonthContext, layers: Layers, cfg: Config, model_pred: pd.Series | None,
    gate: GateResult | None,
) -> tuple[pd.DataFrame, float]:
    tilt = 0.0
    if layers.macro:
        tilt += ctx.regime.quality_tilt
    if layers.sentiment:
        tilt += ctx.mood.quality_tilt
    tilt = float(np.clip(tilt, -MAX_TOTAL_TILT, MAX_TOTAL_TILT))

    scores = score_fundamentals(ctx.metrics, cfg.fundamentals, tilt)
    if scores.empty:
        return pd.DataFrame(), tilt
    table = scores.join(ctx.metrics[["sector", "country", "price"]])
    table = table.join(ctx.sentiment[["narrative_z", "attention_z", "corporate_z",
                                      "veto_crowded", "veto_shock"]])
    table["model_z"] = np.nan
    table["score"] = table["fund_z"]
    if layers.model and gate is not None and gate.active and model_pred is not None:
        table["model_z"] = robust_z(model_pred.reindex(table.index))
        weights = cfg.blend
        table["score"] = (
            weights.fundamentals_weight * table["fund_z"]
            + weights.model_weight * table["model_z"].fillna(0.0)
        )
    if layers.sentiment:
        table["score"] += cfg.sentiment.corporate_weight * table["corporate_z"].fillna(0.0)
    return table, tilt


def _evaluate_candidates(
    table: pd.DataFrame, budget: float, ctx: MonthContext, layers: Layers,
    portfolio: Portfolio, cfg: Config,
) -> pd.DataFrame:
    rules, bank = cfg.rules, cfg.bank
    exposure = _exposure(ctx, portfolio)
    rows = []
    for ticker, row in table.iterrows():
        status, cost_pct, net = "candidato", np.nan, np.nan
        order = size_order(budget, row["price"], _tax_rate(ticker, ctx, rules), bank)
        if ticker in rules.excluded_tickers:
            status = "excluido por configuración"
        elif not row["eligible"] or not np.isfinite(row["score"]):
            status = "datos insuficientes"
        elif layers.sentiment and row["veto_shock"]:
            status = "veto: shock de noticias"
        elif layers.sentiment and row["veto_crowded"]:
            status = "veto: euforia"
        elif order is None:
            status = "precio fuera de presupuesto"
        else:
            cost_pct = order.cost_pct
            net = row["score"] - rules.cost_aversion * cost_pct
            breach = _breaches_caps(ticker, row["sector"], order.notional, exposure, rules)
            if cost_pct > rules.max_cost_pct:
                status = "coste excesivo"
            elif breach:
                status = breach
            elif net < rules.conviction_hurdle:
                status = "no supera el umbral"
        rows.append({"ticker": ticker, "status": status, "cost_pct": cost_pct, "net_score": net})
    verdicts = pd.DataFrame(rows).set_index("ticker")
    return table.join(verdicts).sort_values("score", ascending=False)


def _make_order(ticker: str, budget: float, ctx: MonthContext, cfg: Config,
                reason: str) -> Order | None:
    sized = size_order(budget, float(ctx.close[ticker]), _tax_rate(ticker, ctx, cfg.rules),
                       cfg.bank)
    if sized is None:
        return None
    return Order(ticker, sized.shares, sized.price, sized.notional, sized.fee, sized.tax,
                 sized.total, reason)


def decide(
    ctx: MonthContext, strategy: str, portfolio: Portfolio, cfg: Config,
    model_pred: pd.Series | None = None, gate: GateResult | None = None,
) -> Decision:
    """Función pura: mismos datos y misma cartera producen la misma decisión."""
    layers = STRATEGIES[strategy]
    bank, rules = cfg.bank, cfg.rules
    budget = bank.monthly_amount_eur + portfolio.cash
    warnings: list[str] = []
    orders: list[Order] = []
    ranking, tilt = pd.DataFrame(), 0.0

    if not layers.benchmark_only:
        table, tilt = _score_table(ctx, layers, cfg, model_pred, gate)
        if table.empty:
            warnings.append("Sin fundamentales utilizables este mes.")
        else:
            # El presupuesto se reparte entre las órdenes permitidas, cada una con su comisión.
            remaining = budget
            ticket = budget / bank.max_orders_per_month
            ranking = _evaluate_candidates(table, ticket, ctx, layers, portfolio, cfg)
            chosen: set[str] = set()
            while len(orders) < bank.max_orders_per_month:
                pool = ranking.loc[(ranking["status"] == "candidato")
                                   & ~ranking.index.isin(chosen)]
                if pool.empty:
                    break
                ticker = str(pool["net_score"].idxmax())
                ticket = remaining / (bank.max_orders_per_month - len(orders))
                order = _make_order(ticker, ticket, ctx, cfg, "mejor score neto de costes")
                if order is None or order.cost_pct > rules.max_cost_pct:
                    break
                orders.append(order)
                chosen.add(ticker)
                remaining -= order.total
                ranking = ranking.copy()
                ranking.loc[ticker, "status"] = "elegido"
                if remaining <= 0:
                    break

    if not orders and rules.benchmark_ticker in ctx.universe.index:
        reason = "referencia" if layers.benchmark_only else "ningún valor supera el umbral"
        fallback = _make_order(rules.benchmark_ticker, budget, ctx, cfg, reason)
        if fallback is not None:
            orders.append(fallback)
            if not layers.benchmark_only and fallback.cost_pct > rules.max_cost_pct:
                warnings.append(
                    f"La compra de referencia cuesta un {fallback.cost_pct:.1%}, por encima del "
                    "máximo: se mantiene para cumplir la condición del banco."
                )

    spent = sum(o.total for o in orders)
    if not orders:
        warnings.append("Sin orden posible: el presupuesto no alcanza. El efectivo se acumula.")
    if bank.min_spend_eur > 0 and spent < bank.min_spend_eur:
        warnings.append(
            f"El gasto de {spent:.2f} € no alcanza el mínimo de {bank.min_spend_eur:.2f} € "
            "que exige el banco."
        )
    if not bank.confirmed:
        warnings.append("Importe y comisiones provisionales: confirma la sección [bank].")
    return Decision(ctx.date, strategy, budget, tuple(orders), ranking, ctx.regime, ctx.mood,
                    tilt, gate, tuple(warnings))


def apply_decision(decision: Decision, portfolio: Portfolio, ctx: MonthContext) -> None:
    """Actualiza la cartera. El deslizamiento y los costes salen del valor comprado."""
    spent = 0.0
    for order in decision.orders:
        market_value = order.shares * float(ctx.close[order.ticker])
        units = market_value / float(ctx.tri[order.ticker])
        portfolio.units[order.ticker] = portfolio.units.get(order.ticker, 0.0) + units
        spent += order.total
    portfolio.cash = decision.budget - spent
