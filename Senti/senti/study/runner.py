"""Ejecuta el estudio. Sin `open_holdout`, todo lo posterior a dev_end se descarta antes de modelar."""
import json
import subprocess
import uuid
from datetime import datetime, timezone

import pandas as pd
from statsmodels.stats.multitest import multipletests

from senti import config
from senti.features import sets
from senti.store import db
from senti.study import equity, placebo, power
from senti.study.power_calc import min_detectable_r

MIN_F1 = 0.60


def scorers_for(conn, task):
    """(scorer_id, validado). Prefiere uno validado; si no, el que mas filas tenga para la tarea."""
    row = conn.execute("SELECT scorer_id FROM validation WHERE task=? AND f1>=? ORDER BY f1 DESC",
                       (task, MIN_F1)).fetchone()
    if row:
        return row[0], True
    operator = "!=" if task == "company" else "="
    row = conn.execute(f"SELECT scorer_id FROM score WHERE status='ok' AND target_id {operator} 'ES_POWER' "
                       "GROUP BY scorer_id ORDER BY count(*) DESC").fetchone()
    return (row[0] if row else None), False


def news_start(conn):
    first = conn.execute("SELECT min(available_at) FROM doc WHERE available_at IS NOT NULL").fetchone()[0]
    if first is None:
        raise SystemExit("no hay noticias: ejecuta `senti ingest`")
    return (pd.Timestamp(first) + pd.Timedelta(days=8)).strftime("%Y-%m-%d")


def equity_study(conn, targets, cfg, start, end):
    eq, seed = cfg["equity"], cfg["placebo"]["seed"]
    index = db.get_market(conn, eq["index"])
    scorer_id, validated = scorers_for(conn, "company")
    panels, operable = [], []
    for t in (t for t in targets if t.kind == "equity"):
        prices = db.get_market(conn, t.id)
        if prices.empty:
            continue
        base = equity.frame_for(prices[prices.index <= end], index[index.index <= end],
                                eq["estimation"], eq["gap"])
        days = base.index[base.index >= start]
        docs = sets.load_docs(conn, t.id, scorer_id)
        text = sets.daily(docs, "equity", base.index)
        shuffled = sets.daily(sets.permute_sentiment(docs, seed), "equity", days)
        lagged = placebo.shift(text, cfg["placebo"]["shift_days"])
        part = base.loc[days].join(text.loc[days]).join(lagged.loc[days].add_prefix("lag_"))
        part = part.join(shuffled.add_prefix("perm_"))
        part["ticker"], part["date"] = t.id, part.index
        panels.append(part)
        operable += [t.id] if t.operable else []
    if not panels:
        return {"error": "sin cotizaciones"}
    panel = pd.concat(panels, ignore_index=True).dropna()
    m, full = sets.COLUMNS["M"], sets.COLUMNS["L"]
    out = {"scorer": scorer_id, "validated": validated, "rows": len(panel),
           "from": panel["date"].min(), "to": panel["date"].max(),
           "min_r": min_detectable_r(panel["date"].nunique()), "M_vs_N": equity.contrast(panel, [], m)}
    if scorer_id:
        out["L_vs_M"] = equity.contrast(panel, m, full)
        lag = panel.assign(**{c: panel[f"lag_{c}"] for c in full})
        perm = panel.assign(**{c: panel[f"perm_{c}"] for c in sets.SENTIMENT})
        out["placebo_time"] = equity.contrast(lag, m, full)
        out["placebo_content"] = equity.contrast(perm, m, full)
        out["backtest"] = equity.backtest(panel, full, eq["costs_bp"], operable)
    return out


def power_study(conn, cfg, start, end):
    pw, seed = cfg["power"], cfg["placebo"]["seed"]
    market = db.get_market(conn, "ES_POWER")
    if market.empty:
        return {"error": "sin datos de mercado electrico"}
    market = market[(market.index <= end)]
    base = power.frame_for(market["price"].dropna(), market["gas"].dropna(), market["co2"].dropna(), market)
    scorer_id, validated = scorers_for(conn, "power")
    docs = sets.load_docs(conn, "ES_POWER", scorer_id)
    days = base.index[base.index >= start]
    data = base.loc[days].join(sets.daily(docs, "power", days)).dropna()
    controls = [c for c in base.columns if c != "price"]

    def errors(frame, extra):
        return power.rolling_errors(frame, controls + extra, pw["min_train"], pw["window"])

    def compare(a, b):
        calm = ~a.index.to_series().between(pw["blackout_from"], pw["blackout_to"])
        return power.diebold_mariano(a, b) | {"without_blackout": power.diebold_mariano(a[calm], b[calm])}

    n, m = errors(data, []), errors(data, sets.COLUMNS["M"])
    if n.empty:
        return {"error": f"solo {len(data)} dias utiles; hacen falta mas de {pw['min_train']}"}
    out = {"scorer": scorer_id, "validated": validated, "days": len(n), "from": n.index[0], "to": n.index[-1],
           "mae": {"N": float(n.mean()), "M": float(m.mean())}, "min_r": min_detectable_r(len(n)),
           "M_vs_N": compare(n, m)}
    if scorer_id:
        full = errors(data, sets.COLUMNS["L"])
        out["mae"]["L"] = float(full.mean())
        out["L_vs_M"] = compare(m, full)
        lag = placebo.shift(data[sets.COLUMNS["L"]], cfg["placebo"]["shift_days"])
        shifted = data.assign(**lag).dropna()
        out["placebo_time"] = compare(errors(shifted, sets.COLUMNS["M"]), errors(shifted, sets.COLUMNS["L"]))
        shuffled = sets.daily(sets.permute_sentiment(docs, seed), "power", data.index)
        perm = data.assign(**{c: shuffled[c] for c in sets.SENTIMENT})
        out["placebo_content"] = compare(m, errors(perm, sets.COLUMNS["L"]))
    return out


def holm(results):
    """Holm sobre los contrastes principales; solo cuentan los de puntuadores validados."""
    keys = [k for k in ("H1", "H2") if results[k].get("validated") and results[k].get("L_vs_M")]
    if keys:
        # dos hipotesis fijadas de antemano: la que falte cuenta como p = 1
        ps = [results[k]["L_vs_M"]["p"] for k in keys] + [1.0] * (2 - len(keys))
        adjusted = multipletests(ps, method="holm")[1]
        for k, p in zip(keys, adjusted, strict=False):
            results[k]["L_vs_M"]["p_holm"] = float(p)


def git_commit():
    r = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=config.ROOT, capture_output=True, text=True)
    return r.stdout.strip() or "sin-commit"


def run(conn, open_holdout=False, run_id=None):
    cfg, targets = config.load("study"), config.targets()
    if open_holdout:
        if conn.execute("SELECT 1 FROM run WHERE holdout=1").fetchone():
            raise SystemExit("el tramo reservado ya se abrio; no se puede volver a abrir")
        pending = [t for t in ("company", "power") if not scorers_for(conn, t)[1]]
        if pending:
            raise SystemExit(f"no se abre el tramo reservado sin puntuador validado para: {pending}")
    end = "9999-12-31" if open_holdout else cfg["data"]["dev_end"]
    start = news_start(conn)
    results = {"H1": equity_study(conn, targets, cfg, start, end), "H2": power_study(conn, cfg, start, end)}
    holm(results)
    data = {"docs": conn.execute("SELECT count(*) FROM doc").fetchone()[0],
            "links": conn.execute("SELECT count(*) FROM doc_target").fetchone()[0],
            "scores": conn.execute("SELECT count(*) FROM score").fetchone()[0], "end": end}
    run_id = run_id or uuid.uuid4().hex[:10]
    with conn:
        conn.execute("INSERT INTO run VALUES (?,?,?,?,?,?,?)", (
            run_id, datetime.now(timezone.utc).isoformat(), git_commit(), json.dumps(cfg),
            json.dumps(data), json.dumps(results), int(open_holdout)))
    return run_id, results
