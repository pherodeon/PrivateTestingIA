"""Informe mensual en HTML autocontenido."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from jinja2 import Environment, select_autoescape

from .backtest import ShadowResult, evaluate, layer_contribution
from .config import Config
from .decision import Decision

TEMPLATE = """<!doctype html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Decisión {{ month }}</title>
<style>
:root { --bg:#faf9f6; --ink:#1f2328; --muted:#5f6670; --line:#dcd9d2; --card:#fff;
        --accent:#0b6b5d; --warn-bg:#fdf3dc; --warn-ink:#6b4e00; }
@media (prefers-color-scheme: dark) { :root { --bg:#16181b; --ink:#e8e6e1; --muted:#a2a8b0;
  --line:#33373d; --card:#1f2226; --accent:#5ec9b5; --warn-bg:#3a2f12; --warn-ink:#f2d78a; } }
* { box-sizing:border-box; }
body { margin:0; background:var(--bg); color:var(--ink); line-height:1.5;
       font:16px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif; }
main { max-width:980px; margin:0 auto; padding:32px 16px 64px; }
h1 { font-size:1.7rem; margin:0 0 4px; } h2 { font-size:1.15rem; margin:36px 0 10px; }
.sub { color:var(--muted); margin:0 0 24px; }
.hero { background:var(--card); border:1px solid var(--line); border-left:4px solid var(--accent);
        border-radius:8px; padding:18px 20px; }
.hero strong { font-size:1.3rem; display:block; }
.warn { background:var(--warn-bg); color:var(--warn-ink); border-radius:8px; padding:10px 14px;
        margin:12px 0 0; } .warn ul { margin:0; padding-left:18px; }
.scroll { overflow-x:auto; border:1px solid var(--line); border-radius:8px; background:var(--card); }
table { border-collapse:collapse; width:100%; font-size:.9rem; }
th,td { padding:7px 10px; border-bottom:1px solid var(--line); text-align:right;
        white-space:nowrap; font-variant-numeric:tabular-nums; }
th { color:var(--muted); font-weight:600; } tr:last-child td { border-bottom:0; }
th:first-child,td:first-child,.left { text-align:left; }
.grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(200px,1fr)); gap:12px; }
.tile { background:var(--card); border:1px solid var(--line); border-radius:8px; padding:12px 14px; }
.tile span { color:var(--muted); font-size:.85rem; display:block; }
.note { color:var(--muted); font-size:.9rem; }
.llm { white-space:pre-wrap; background:var(--card); border:1px solid var(--line);
       border-radius:8px; padding:14px 16px; }
</style></head><body><main>
<h1>Decisión de {{ month }}</h1>
<p class="sub">{{ banner }}</p>

<div class="hero">
{% if orders %}
  {% for o in orders %}<strong>Comprar {{ o.shares }} × {{ o.ticker }}</strong>
  <div>{{ "%.2f"|format(o.price) }} € por acción · total {{ "%.2f"|format(o.total) }} €
  (comisión {{ "%.2f"|format(o.fee) }} €, impuesto {{ "%.2f"|format(o.tax) }} €) ·
  coste {{ "%.2f"|format(o.cost_pct * 100) }} % · {{ o.reason }}</div>{% endfor %}
{% else %}<strong>Sin orden este mes</strong>{% endif %}
</div>
{% if warnings %}<div class="warn"><ul>{% for w in warnings %}<li>{{ w }}</li>{% endfor %}</ul></div>{% endif %}

<h2>Contexto</h2>
<div class="grid">
  <div class="tile"><span>Régimen macro</span>{{ regime }}</div>
  <div class="tile"><span>Ánimo de mercado</span>{{ mood }}</div>
  <div class="tile"><span>Inclinación a calidad</span>{{ "%+.2f"|format(tilt) }}</div>
  <div class="tile"><span>Modelo predictivo</span>{{ gate_text }}</div>
</div>

<h2>Mejores candidatos</h2>
{% if ranking %}<div class="scroll"><table><thead><tr><th>Ticker</th><th class="left">Sector</th>
<th>Score</th><th>Valor</th><th>Calidad</th><th>Modelo</th><th>Narrativa</th><th>Coste</th>
<th class="left">Estado</th></tr></thead><tbody>
{% for r in ranking %}<tr><td>{{ r.ticker }}</td><td class="left">{{ r.sector }}</td>
<td>{{ r.score }}</td><td>{{ r.value }}</td><td>{{ r.quality }}</td><td>{{ r.model }}</td>
<td>{{ r.narrative }}</td><td>{{ r.cost }}</td><td class="left">{{ r.status }}</td></tr>
{% endfor %}</tbody></table></div>{% else %}<p class="note">Sin ranking disponible.</p>{% endif %}
{% if vetoes %}<p class="note">Vetos activos: {{ vetoes }}.</p>{% endif %}

{% if llm %}<h2>Abogado del diablo</h2><div class="llm">{{ llm }}</div>{% endif %}

{% if evaluation %}
<h2>Carteras sombra</h2>
<div class="scroll"><table><thead><tr><th>Estrategia</th><th>Meses</th><th>Valor final</th>
<th>TIR</th><th>Exceso anual</th><th>Error de seguimiento</th><th>t</th><th>Costes</th>
<th>Años para detectarlo</th><th class="left">Veredicto</th></tr></thead><tbody>
{% for r in evaluation %}<tr><td>{{ r.name }}</td><td>{{ r.months }}</td><td>{{ r.final }}</td>
<td>{{ r.xirr }}</td><td>{{ r.excess }}</td><td>{{ r.te }}</td><td>{{ r.t }}</td>
<td>{{ r.cost }}</td><td>{{ r.years }}</td><td class="left">{{ r.verdict }}</td></tr>
{% endfor %}</tbody></table></div>
<p class="note">Umbral corregido por comparaciones múltiples. «Años para detectarlo» es lo que
tardaría un contraste al 5 % con potencia del 80 % en confirmar ese exceso, si fuese real.</p>

<h2>Aporte de cada capa frente a fundamentales</h2>
<div class="scroll"><table><thead><tr><th>Capa</th><th>Exceso anual</th><th>t</th>
<th>Meses con la misma compra</th></tr></thead><tbody>
{% for r in layers %}<tr><td>{{ r.name }}</td><td>{{ r.excess }}</td><td>{{ r.t }}</td>
<td>{{ r.same }}</td></tr>{% endfor %}</tbody></table></div>
{% endif %}
</main></body></html>
"""


def _fmt(value: float, pattern: str = "{:+.2f}") -> str:
    return pattern.format(value) if value is not None and np.isfinite(value) else "—"


def _ranking_rows(ranking: pd.DataFrame, top: int) -> list[dict]:
    if ranking.empty:
        return []
    rows = []
    for ticker, r in ranking.head(top).iterrows():
        rows.append({
            "ticker": ticker, "sector": r["sector"], "score": _fmt(r["score"]),
            "value": _fmt(r["value_z"]), "quality": _fmt(r["quality_z"]),
            "model": _fmt(r["model_z"]), "narrative": _fmt(r["narrative_z"]),
            "cost": _fmt(r["cost_pct"] * 100, "{:.2f} %"), "status": r["status"],
        })
    return rows


def _evaluation_rows(result: ShadowResult) -> tuple[list[dict], list[dict]]:
    table = evaluate(result)
    rows = [{
        "name": name, "months": int(r["months"]), "final": _fmt(r["final_value"], "{:,.0f} €"),
        "xirr": _fmt(r["xirr"] * 100, "{:.1f} %"),
        "excess": _fmt(r["excess_annual"] * 100, "{:+.1f} %"),
        "te": _fmt(r["tracking_error"] * 100, "{:.1f} %"), "t": _fmt(r["tstat"]),
        "cost": _fmt(r["total_cost"], "{:,.0f} €"),
        "years": _fmt(r["months_needed"] / 12, "{:.0f}"), "verdict": r["verdict"],
    } for name, r in table.iterrows()]
    layers = [{
        "name": name, "excess": _fmt(r["excess_annual"] * 100, "{:+.1f} %"), "t": _fmt(r["tstat"]),
        "same": _fmt(r["same_pick_share"] * 100, "{:.0f} %"),
    } for name, r in layer_contribution(result).iterrows()]
    return rows, layers


def render_report(decision: Decision, cfg: Config, path: str | Path,
                  shadows: ShadowResult | None = None, llm_text: str | None = None,
                  banner: str = "", top: int = 12) -> Path:
    gate = decision.gate
    if gate is None:
        gate_text = "sin evaluar"
    elif gate.active:
        gate_text = f"activo (t={gate.tstat:.2f}, {gate.months} meses)"
    else:
        gate_text = f"sin peso ({gate.months} meses evaluados)"
    vetoes = ""
    if not decision.ranking.empty:
        flagged = decision.ranking.loc[decision.ranking["status"].str.startswith("veto")]
        vetoes = ", ".join(f"{k} ({v.removeprefix('veto: ')})"
                           for k, v in flagged["status"].items())
    evaluation, layers = _evaluation_rows(shadows) if shadows is not None else ([], [])
    environment = Environment(autoescape=select_autoescape(default_for_string=True))
    html = environment.from_string(TEMPLATE).render(
        month=decision.date.strftime("%Y-%m"), banner=banner or f"Estrategia: {decision.strategy}",
        orders=decision.orders, warnings=decision.warnings, regime=decision.regime.label,
        mood=decision.mood.label, tilt=decision.quality_tilt, gate_text=gate_text,
        ranking=_ranking_rows(decision.ranking, top), vetoes=vetoes, llm=llm_text,
        evaluation=evaluation, layers=layers,
    )
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html, encoding="utf-8")
    return path
