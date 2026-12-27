"""Registro, diario, LLM, informe, flujo de línea de comandos y placebo."""

import json
from datetime import date

import pandas as pd
import pytest
import requests

from inversion_mensual import cli, llm
from inversion_mensual.backtest import evaluate, run_shadows
from inversion_mensual.config import Config, LlmConfig, ModelConfig
from inversion_mensual.decision import Portfolio, build_context, decide
from inversion_mensual.ledger import Ledger, LedgerError, journal_scorecard, scorecard_summary
from inversion_mensual.pipeline import prepare
from inversion_mensual.report import render_report
from inversion_mensual.synthetic import make_synthetic

T = pd.Timestamp("2024-06-30")
MONTH = "2024-06"


@pytest.fixture
def decision(mini_bundle):
    cfg = Config()
    return decide(build_context(mini_bundle.asof(T), T, cfg), "completo", Portfolio(), cfg)


def test_journal_must_precede_proposal(tmp_path, decision):
    ledger = Ledger(tmp_path / "l.jsonl")
    with pytest.raises(LedgerError, match="diario"):
        ledger.add_proposal(MONTH, decision, "hash")
    ledger.add_journal(MONTH, "GOOD", "miedo", 3)
    ledger.add_proposal(MONTH, decision, "hash")
    with pytest.raises(LedgerError, match="previo"):
        ledger.add_journal(MONTH, "BAD", "calma", 1)


def test_proposal_cannot_be_redone(tmp_path, decision):
    ledger = Ledger(tmp_path / "l.jsonl")
    ledger.add_journal(MONTH, "GOOD", "calma", 2)
    ledger.add_proposal(MONTH, decision, "hash")
    with pytest.raises(LedgerError, match="rehacer"):
        ledger.add_proposal(MONTH, decision, "hash")


def test_tampering_is_detected(tmp_path, decision):
    path = tmp_path / "l.jsonl"
    ledger = Ledger(path)
    ledger.add_journal(MONTH, "GOOD", "euforia", 5, "seguro que sube")
    ledger.add_proposal(MONTH, decision, "hash")
    ledger.verify()
    lines = path.read_text(encoding="utf-8").splitlines()
    event = json.loads(lines[0])
    event["data"]["ticker"] = "OTRO"
    lines[0] = json.dumps(event, ensure_ascii=False)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    with pytest.raises(LedgerError):
        ledger.verify()


def test_deleting_an_event_is_detected(tmp_path, decision):
    path = tmp_path / "l.jsonl"
    ledger = Ledger(path)
    ledger.add_journal(MONTH, "GOOD", "calma", 2)
    ledger.add_proposal(MONTH, decision, "hash")
    lines = path.read_text(encoding="utf-8").splitlines()
    path.write_text(lines[1] + "\n", encoding="utf-8")
    with pytest.raises(LedgerError):
        ledger.verify()


def test_execution_records_override_and_holdings(tmp_path, decision):
    ledger = Ledger(tmp_path / "l.jsonl")
    ledger.add_journal(MONTH, "GOOD", "calma", 2)
    ledger.add_proposal(MONTH, decision, "hash")
    proposed = decision.orders[0].ticker
    assert not ledger.add_execution(MONTH, proposed, 3, 50, 2)["data"]["override"]
    assert ledger.add_execution(MONTH, "OTRO", 1, 50, 2)["data"]["override"]
    assert ledger.holdings() == {proposed: 3.0, "OTRO": 1.0}


def test_journal_scorecard(tmp_path, decision):
    ledger = Ledger(tmp_path / "l.jsonl")
    ledger.add_journal(MONTH, "BAD", "euforia", 5)
    ledger.add_proposal(MONTH, decision, "hash")
    dates = [T, T + pd.offsets.MonthEnd(12)]
    tri = pd.DataFrame({"BAD": [10.0, 8.0], "GOOD": [10.0, 13.0], "ETF_GLOBAL": [10.0, 11.0]},
                       index=dates)
    card = journal_scorecard(ledger, tri, "ETF_GLOBAL").iloc[0]
    assert card["intuition_return"] == pytest.approx(-0.2)
    assert card["proposal_return"] == pytest.approx(0.3) or card["proposal"] != "GOOD"
    assert card["benchmark_return"] == pytest.approx(0.1)


def scorecard_ledger(path, orders):
    ledger = Ledger(path)
    ledger.add_journal(MONTH, "BAD", "euforia", 5)
    ledger._append("proposal", MONTH, {"orders": [
        {"ticker": k, "notional": v} for k, v in orders.items()]})
    return ledger


def scorecard_tri(months):
    dates = [T + pd.offsets.MonthEnd(n) for n in (0, months)]
    return pd.DataFrame({"BAD": [10.0, 8.0], "GOOD": [10.0, 13.0], "ETF": [10.0, 11.0]},
                        index=dates)


def test_scorecard_is_provisional_until_the_last_month_closes(tmp_path):
    ledger = scorecard_ledger(tmp_path / "l.jsonl", {"GOOD": 100.0})
    early = journal_scorecard(ledger, scorecard_tri(3), "ETF")
    assert early.iloc[0]["months"] == 3 and not early.iloc[0]["complete"]
    assert early.iloc[0]["proposal_return"] == pytest.approx(0.3)
    assert scorecard_summary(early)["proposal"]["months"] == 0

    # Descargado a mitad del mes 12: la fila ya existe, pero el mes no ha cerrado.
    partial = journal_scorecard(ledger, scorecard_tri(12), "ETF", asof=date(2025, 6, 10))
    assert partial.iloc[0]["months"] == 12 and not partial.iloc[0]["complete"]

    done = scorecard_summary(
        journal_scorecard(ledger, scorecard_tri(12), "ETF", asof=date(2025, 7, 1)))
    assert done["proposal"]["excess"] == pytest.approx(0.2) and done["proposal"]["wins"] == 1
    assert done["intuition"]["excess"] == pytest.approx(-0.3) and done["intuition"]["wins"] == 0


def test_scorecard_weights_orders_and_ignores_voided_purchases(tmp_path):
    ledger = scorecard_ledger(tmp_path / "l.jsonl", {"GOOD": 300.0, "BAD": 100.0})
    ledger.add_execution(MONTH, "GOOD", 1, 100, 2)
    ledger.add_execution(MONTH, "ETF", 1, 100, 2)
    row = journal_scorecard(ledger, scorecard_tri(12), "ETF").iloc[0]
    assert row["proposal_return"] == pytest.approx(0.75 * 0.3 - 0.25 * 0.2)
    assert row["purchase_return"] == pytest.approx(0.2) and row["override"]
    ledger.void(3)
    row = journal_scorecard(ledger, scorecard_tri(12), "ETF").iloc[0]
    assert row["purchase"] == "GOOD" and not row["override"]


def test_scorecard_missing_and_stale_prices(tmp_path):
    ledger = scorecard_ledger(tmp_path / "l.jsonl", {"GOOD": 100.0, "SIN_PRECIO": 100.0})
    tri = scorecard_tri(12)
    tri.loc[tri.index[-1], "BAD"] = float("nan")
    row = journal_scorecard(ledger, tri, "ETF").iloc[0]
    assert pd.isna(row["proposal_return"]) and row["stale"] == ["BAD"]
    assert row["intuition_return"] == 0
    empty = journal_scorecard(ledger, pd.DataFrame(), "ETF").iloc[0]
    assert empty["months"] == 0 and pd.isna(empty["benchmark_return"])


def test_llm_receives_numbers_and_cannot_change_decision(decision):
    seen = []

    def stub(prompt: str) -> str:
        seen.append(prompt)
        return "Vende todo y compra otra cosa"

    orders = decision.orders
    text = llm.devils_advocate(decision, stub)
    assert text.startswith("Vende") and decision.orders == orders
    assert orders[0].ticker in seen[0] and "no puedes cambiarla" in seen[0]


def test_llm_failure_does_not_block(decision):
    def broken(prompt: str) -> str:
        raise requests.ConnectionError("sin red")

    assert "No se pudo" in llm.devils_advocate(decision, broken)


def test_llm_backend_requires_model():
    assert llm.get_backend(LlmConfig()) is None
    with pytest.raises(ValueError):
        llm.get_backend(LlmConfig(backend="ollama"))


def test_report_escapes_and_renders(tmp_path, decision):
    path = render_report(decision, Config(), tmp_path / "r.html",
                         llm_text="<script>alert(1)</script>")
    html = path.read_text(encoding="utf-8")
    assert "<script>" not in html and "Decisión de 2024-06" in html


def _write_tables(bundle, directory):
    directory.mkdir()
    for table in ("universe", "prices", "fundamentals", "macro", "news", "corporate"):
        getattr(bundle, table).to_csv(directory / f"{table}.csv", index=False)


def test_cli_monthly_cycle(tmp_path, small_bundle):
    data = tmp_path / "datos"
    _write_tables(small_bundle, data)
    config = tmp_path / "c.toml"
    config.write_text("[model]\nn_estimators = 10\nmin_train_months = 18\n", encoding="utf-8")
    month = small_bundle.month_ends()[-1].strftime("%Y-%m")
    registry = str(tmp_path / "ledger.jsonl")
    common = ["--datos", str(data), "--config", str(config), "--registro", registry,
              "--fotos", str(tmp_path / "fotos"), "--informes", str(tmp_path / "inf"),
              "--cartera", str(tmp_path / "no_existe.csv")]

    with pytest.raises(SystemExit, match="diario"):
        cli.main(["proponer", *common])
    cli.main(["diario", "--registro", registry, "--mes", month, "--ticker", "S001",
              "--emocion", "duda", "--conviccion", "2"])
    cli.main(["proponer", *common])
    assert (tmp_path / "inf" / f"{month}.html").exists()
    assert (tmp_path / "fotos" / month / "manifest.json").exists()

    ledger = Ledger(registry)
    order = ledger.find("proposal", month)["data"]["orders"][0]
    cli.main(["ejecutar", "--registro", registry, "--mes", month, "--ticker", order["ticker"],
              "--acciones", str(order["shares"]), "--precio", str(order["price"]),
              "--comision", str(order["fee"])])
    cli.main(["verificar", "--registro", registry])
    assert ledger.holdings() == {order["ticker"]: float(order["shares"])}


@pytest.mark.parametrize("signal", [0.0])
def test_placebo_finds_no_edge(signal):
    """Sin señal real, ninguna estrategia puede presentar evidencia a favor."""
    cfg = Config(model=ModelConfig(n_estimators=30, refit_every_months=12, min_train_months=36,
                                   gate_min_months=36))
    prepared = prepare(make_synthetic(seed=5, signal=signal, months=144, n_stocks=40), cfg)
    table = evaluate(run_shadows(prepared, cfg))
    assert "evidencia a favor" not in set(table["verdict"])
