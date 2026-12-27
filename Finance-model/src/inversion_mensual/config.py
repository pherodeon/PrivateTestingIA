"""Configuración tipada, cargada desde TOML."""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field, fields, is_dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class BankConfig:
    confirmed: bool = False  # Falso mientras importes y comisiones sean provisionales.
    monthly_amount_eur: float = 200.0
    min_spend_eur: float = 0.0
    max_orders_per_month: int = 1
    fee_fixed_eur: float = 2.0
    fee_pct: float = 0.002
    fee_min_eur: float = 2.0
    custody_fee_monthly_eur: float = 0.0
    slippage_bps: float = 25.0


@dataclass(frozen=True)
class RulesConfig:
    benchmark_ticker: str = "ETF_GLOBAL"
    excluded_tickers: tuple[str, ...] = ()
    max_asset_weight: float = 0.10
    sector_caps: dict[str, float] = field(default_factory=lambda: {"Utilities": 0.10})
    default_sector_cap: float = 0.30
    # Con poco capital cualquier compra rompería los límites: se mide sobre este mínimo.
    caps_floor_eur: float = 10_000.0
    conviction_hurdle: float = 0.50  # Por debajo, se compra la referencia.
    max_cost_pct: float = 0.02
    cost_aversion: float = 25.0  # Puntos de score por unidad de coste: 1 % = 0,25 puntos.
    transaction_tax: dict[str, float] = field(
        default_factory=lambda: {"ES": 0.002, "FR": 0.004, "IT": 0.001, "GB": 0.005}
    )


@dataclass(frozen=True)
class FundamentalsConfig:
    value_metrics: tuple[str, ...] = ("earnings_yield", "fcf_yield", "book_to_price",
                                      "dividend_yield")
    quality_metrics: tuple[str, ...] = ("roe", "gross_profitability", "balance_strength",
                                        "earnings_stability")
    min_coverage: float = 0.60
    max_age_months: int = 18
    financial_sectors: tuple[str, ...] = ("Financials",)
    value_weight: float = 0.50
    sector_shrinkage: float = 5.0


@dataclass(frozen=True)
class MacroConfig:
    history_months: int = 120
    min_history_months: int = 36
    max_tilt: float = 0.15
    # Cada entrada: [serie, signo, transformación]. Transformaciones: level, yoy, chg6.
    growth: tuple[tuple[Any, ...], ...] = (("INDPRO", 1, "yoy"), ("T10Y2Y", 1, "level"),
                                           ("UNRATE", -1, "chg6"))
    inflation: tuple[tuple[Any, ...], ...] = (("CPIAUCSL", 1, "yoy"),)
    credit: tuple[tuple[Any, ...], ...] = (("BAMLH0A0HYM2", 1, "level"),)
    valuation: tuple[tuple[Any, ...], ...] = (("CAPE", 1, "level"),)


@dataclass(frozen=True)
class SentimentConfig:
    positioning: tuple[tuple[Any, ...], ...] = (("VIXCLS", -1, "level"),
                                                ("BAMLH0A0HYM2", -1, "level"),
                                                ("BULL_BEAR", 1, "level"))
    extreme_market_z: float = 1.5
    market_tilt: float = 0.10
    history_months: int = 36
    min_history_months: int = 12
    extreme_narrative_z: float = 2.5
    extreme_attention_z: float = 1.5
    crowded_return_quantile: float = 0.75
    shock_cooldown_months: int = 2
    corporate_weight: float = 0.10
    corporate_max_age_months: int = 6


@dataclass(frozen=True)
class ModelConfig:
    horizon_months: int = 12
    min_train_months: int = 60
    refit_every_months: int = 3
    seed: int = 42
    n_estimators: int = 150
    learning_rate: float = 0.03
    num_leaves: int = 7
    min_child_samples: int = 50
    # Compuerta: el modelo pesa cero hasta batir al score con evidencia suficiente.
    gate_min_months: int = 60
    gate_min_tstat: float = 2.0


@dataclass(frozen=True)
class BlendConfig:
    fundamentals_weight: float = 0.70
    model_weight: float = 0.30


@dataclass(frozen=True)
class LlmConfig:
    backend: str = "none"  # none | anthropic | ollama
    model: str = ""
    max_tokens: int = 1200


@dataclass(frozen=True)
class DataConfig:
    """Descarga de datos reales (Yahoo Finance y FRED)."""

    prices_start: str = "2012-01-01"
    macro_start: str = "1990-01-01"
    # Plazo legal en la UE para publicar las cuentas anuales: cuatro meses tras el cierre.
    annual_lag_days: int = 120
    restatement_tolerance: float = 0.005
    # Series de mercado: no se revisan y se conocen al día siguiente. El resto usa añadas.
    market_series: tuple[str, ...] = ("T10Y2Y", "T10Y3M", "BAA10Y", "VIXCLS", "BAMLH0A0HYM2",
                                      "DGS10", "DGS2")
    market_lag_days: int = 1
    request_pause_s: float = 0.5
    retries: int = 3
    repair_prices: bool = True
    # Yahoo omite las líneas a cero: sin línea de dividendos se asume que no se pagaron.
    dividends_missing_as_zero: bool = True


MAX_GROUPS = 6  # Con la cartera y la referencia, ocho líneas: más no se distinguen.


@dataclass(frozen=True)
class ResultsConfig:
    """Grupos de valores que la web dibuja como líneas separadas. No influyen en la decisión."""

    # Nombre -> {"include": [...]} (solo esos) o {"exclude": [...]} (todos menos esos).
    groups: dict[str, dict[str, list[str]]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if len(self.groups) > MAX_GROUPS:
            raise ValueError(f"[results.groups]: máximo {MAX_GROUPS} grupos y hay "
                             f"{len(self.groups)}")
        for name, rule in self.groups.items():
            if (not isinstance(rule, dict) or len(rule) != 1
                    or not set(rule) <= {"include", "exclude"}
                    or not all(isinstance(v, list) and v and all(isinstance(t, str) for t in v)
                               for v in rule.values())):
                raise ValueError(f"[results.groups] «{name}»: usa "
                                 '{ include = ["TICKER"] } o { exclude = ["TICKER"] }')


@dataclass(frozen=True)
class Config:
    bank: BankConfig = field(default_factory=BankConfig)
    rules: RulesConfig = field(default_factory=RulesConfig)
    fundamentals: FundamentalsConfig = field(default_factory=FundamentalsConfig)
    macro: MacroConfig = field(default_factory=MacroConfig)
    sentiment: SentimentConfig = field(default_factory=SentimentConfig)
    model: ModelConfig = field(default_factory=ModelConfig)
    blend: BlendConfig = field(default_factory=BlendConfig)
    llm: LlmConfig = field(default_factory=LlmConfig)
    data: DataConfig = field(default_factory=DataConfig)
    results: ResultsConfig = field(default_factory=ResultsConfig)


def _freeze(value: Any) -> Any:
    if isinstance(value, list):
        return tuple(_freeze(v) for v in value)
    return value


def _build(cls: type, raw: dict[str, Any]) -> Any:
    known = {f.name: f for f in fields(cls)}
    unknown = sorted(set(raw) - set(known))
    if unknown:
        raise ValueError(f"Claves desconocidas en [{cls.__name__}]: {unknown}")
    kwargs: dict[str, Any] = {}
    for key, value in raw.items():
        default_type = known[key].default_factory if callable(known[key].default_factory) else None
        if isinstance(default_type, type) and is_dataclass(default_type):
            kwargs[key] = _build(default_type, value)
        else:
            kwargs[key] = _freeze(value)
    return cls(**kwargs)


def load_config(path: str | Path | None = None) -> Config:
    """Carga un TOML. Sin ruta, usa los valores por defecto."""
    if path is None:
        return Config()
    with open(path, "rb") as handle:
        return _build(Config, tomllib.load(handle))


def load_env(path: str | Path) -> None:
    """Lee claves de un ``.env`` (``NOMBRE=valor``). El entorno real tiene prioridad."""
    path = Path(path)
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        name, separator, value = line.partition("=")
        value = value.strip().strip("\"'")
        if separator and value and not name.lstrip().startswith("#"):
            os.environ.setdefault(name.strip(), value)
