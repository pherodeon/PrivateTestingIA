import numpy as np
import pandas as pd
import pytest

from senti import config
from senti.report import html
from senti.store import db
from senti.study import runner


def build(path):
    conn = db.connect(path)
    rng = np.random.default_rng(0)
    days = pd.date_range("2024-03-01", "2026-12-30")
    sessions = days[days.day_of_week < 5].strftime("%Y-%m-%d")
    for key in ["^IBEX"] + [t.id for t in config.targets() if t.kind == "equity"]:
        opening = 10 + rng.random(len(sessions))
        db.put_market(conn, key, pd.DataFrame(
            {"open": opening, "close": opening * (1 + rng.normal(0, 0.01, len(sessions))),
             "volume": rng.integers(100, 1000, len(sessions)), "dividend": 0.0}, index=sessions))
    names = ["price", "gas", "co2", "demand", "wind", "solar", "nuclear"]
    db.put_market(conn, "ES_POWER", pd.DataFrame(rng.random((len(days), 7)) * 100,
                                                 columns=names, index=days.strftime("%Y-%m-%d")))
    with conn:
        for i, when in enumerate(pd.date_range("2025-01-01 10:00", "2026-12-30", freq="11h", tz="UTC")):
            doc = str(i)
            conn.execute("INSERT INTO doc (doc_id, lang, available_at, group_id) VALUES (?,?,?,?)",
                         (doc, "es", when.isoformat(), doc))
            for target in ("IBE", "REP", "ES_POWER"):
                conn.execute("INSERT INTO doc_target VALUES (?,?,?,?)", (doc, target, "r", 2))
                if target != "ES_POWER":
                    conn.execute("INSERT INTO score VALUES (?,?,?,?,NULL,NULL,'ok',0,1)",
                                 (doc, target, "s", int(rng.integers(-1, 2))))
    return conn


def test_study_runs_keeps_holdout_closed_and_reports(tmp_path):
    conn = build(tmp_path / "e2e.db")
    run_id, results = runner.run(conn)
    h1, h2 = results["H1"], results["H2"]
    assert h1["to"] <= "2026-06-30" and h2["to"] <= "2026-06-30"
    assert h1["L_vs_M"]["n"] > 100 and h1["backtest"]["trades"] > 0
    assert h2["days"] > 300 and "L_vs_M" not in h2  # sin LLM, H2 solo compara N con M
    assert not h1["validated"] and "p_holm" not in h1["L_vs_M"]
    assert "Sentimiento" in html.render(conn, run_id, tmp_path / "r.html").read_text(encoding="utf-8")
    with pytest.raises(SystemExit):
        runner.run(conn, open_holdout=True)
