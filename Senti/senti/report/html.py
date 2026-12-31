import json

import jinja2
import plotly.graph_objects as go

TEMPLATE = """<!doctype html><html lang="es"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Senti {{ run_id }}</title>
<style>body{font-family:system-ui;max-width:860px;margin:auto;padding:1em}td,th{border:1px solid #ccc;
padding:4px 8px;text-align:left}table{border-collapse:collapse}.warn{background:#fff3cd;padding:8px}</style>
<h1>Sentimiento de noticias y mercado</h1>
<p>Ejecución {{ run_id }} · {{ created }} · commit {{ commit }} · {{ "TRAMO RESERVADO ABIERTO" if holdout
else "solo tramo de desarrollo" }}</p>
<p class="warn">No es una señal de inversión. Un resultado nulo no descarta un efecto pequeño.</p>
{% for key, title in [("H1","H1 · Bolsa"), ("H2","H2 · Electricidad")] %}{% set r = results[key] %}
<h2>{{ title }}</h2>
{% if r.error %}<p>{{ r.error }}</p>{% else %}
<p>{{ r.get("from") }} a {{ r.to }} · correlación mínima detectable {{ "%.3f"|format(r.min_r) }} ·
puntuador: {{ r.scorer or "ninguno" }} {% if r.scorer and not r.validated %}<b>SIN VALIDAR: L es
exploratorio</b>{% endif %}</p>
<table><tr><th>Contraste</th><th>p</th><th>p Holm</th><th>Efecto (IC 95 %)</th></tr>
{% for name in ["M_vs_N","L_vs_M","placebo_time","placebo_content"] %}{% set c = r.get(name) %}{% if c %}
<tr><td>{{ name }}</td><td>{{ "%.3f"|format(c.p) }}</td><td>{{ "%.3f"|format(c.p_holm) if c.p_holm is
defined else "—" }}</td><td>{% if c.coef is defined %}{% for k, v in c.coef.items() %}{{ k }}:
{{ "%.5f"|format(v[0]) }} [{{ "%.5f"|format(v[1]) }}, {{ "%.5f"|format(v[2]) }}]<br>{% endfor %}
{% else %}mejora de MAE {{ "%.3f"|format(c.gain) }} €/MWh [{{ "%.3f"|format(c.low) }},
{{ "%.3f"|format(c.high) }}] · sin apagón {{ "%.3f"|format(c.without_blackout.gain) }}{% endif %}</td></tr>
{% endif %}{% endfor %}</table>
{% if r.mae %}{{ charts[key] }}{% endif %}
{% if r.backtest %}<p>Backtest (exploratorio, sin Endesa): {{ r.backtest.trades }} operaciones, bruto
{{ "%.1f"|format(r.backtest.gross_bp) }} pb; neto {% for c, v in r.backtest.net_bp.items() %}{{ c }} pb de
coste: {{ "%.1f"|format(v) }} pb. {% endfor %}</p>{% endif %}
{% endif %}{% endfor %}
<h2>Versión de datos y configuración</h2><pre>{{ data }}
{{ config }}</pre></html>"""


def render(conn, run_id, out):
    row = conn.execute("SELECT created, git_commit, config, data, results, holdout FROM run WHERE run_id=?",
                       (run_id,)).fetchone()
    if not row:
        raise SystemExit(f"run desconocido: {run_id}")
    created, commit, cfg, data, results, holdout = row
    results = json.loads(results)
    charts = {}
    mae = results["H2"].get("mae")
    if mae:
        figure = go.Figure(go.Bar(x=list(mae), y=list(mae.values())))
        figure.update_layout(title="Error absoluto medio (€/MWh)", height=300)
        charts["H2"] = figure.to_html(full_html=False, include_plotlyjs=True)
    html = jinja2.Template(TEMPLATE).render(run_id=run_id, created=created[:16], commit=commit,
                                            holdout=holdout, results=results, charts=charts,
                                            data=data, config=cfg)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    return out
