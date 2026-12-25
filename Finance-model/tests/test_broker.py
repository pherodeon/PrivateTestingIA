"""Excel de ING: importes, posiciones previas, repetición y costes pendientes."""

import openpyxl
import pytest
from fastapi.testclient import TestClient

from inversion_mensual import broker, cli, realdata, web
from inversion_mensual.ledger import Ledger
from inversion_mensual.movements import MovementError

NAMES = {"ELECTRICA": "AAA.MC", "TEXTIL": "BBB.MC", "MINERA": "MMM"}
ROWS = [  # Como en ING: lo más reciente arriba.
    ("17/12/2026", "DIVIDENDO", "MINERA", 3, 0.157, 0.28),
    ("30/09/2026", "COMPRA", "MINERA", 3, 87.79, 236.8),
    ("10/07/2026", "DIVIDENDO", "ELÉCTRICA", 90, 1, 72.9),
    ("26/05/2026", "VENTA", "ELÉCTRICA", 30, 20, 595),
    ("24/04/2026", "ALTA TITULAR", "ELÉCTRICA", 20, 0, 0),
    ("15/09/2025", "COMPRA", "TEXTIL", 2, 46.26, 96.86),
    ("08/01/2025", "DIVIDENDO", "ELÉCTRICA", 100, 0.5, 40.5),
]


def write(path, rows=ROWS):
    book = openpyxl.Workbook()
    sheet = book.active
    sheet["A2"] = "Movimientos de la Cartera"
    header = ["FECHA", "OPERACIÓN", None, "VALOR", None, "MERCADO", "TÍTULOS",
              "PRECIO EN DIVISA ORIGEN", None, "IMPORTE TOTAL (€)"]
    for column, text in enumerate(header, 1):
        sheet.cell(7, column, text)
    for line, (day, operation, name, shares, price, total) in enumerate(rows, 8):
        values = [day, operation, None, name, None, "X", shares, price, None, total]
        for column, value in enumerate(values, 1):
            sheet.cell(line, column, value)
    book.save(path)
    return path


@pytest.fixture
def ledger(tmp_path):
    return Ledger(tmp_path / "registro" / "ledger.jsonl")


def load(tmp_path, ledger, rows=ROWS):
    plan = broker.plan_import(write(tmp_path / "Broker.xlsx", rows), NAMES, ledger)
    ledger.add_movements(plan.new)
    return plan


def test_cash_matches_excel_and_holdings_reconcile(tmp_path, ledger):
    plan = load(tmp_path, ledger)
    assert plan.warnings == [] and plan.skipped == 0
    assert ledger.holdings() == {"AAA.MC": 90, "BBB.MC": 2, "MMM": 3}
    cash = {(m.date, m.type): m.cash for m in plan.new}
    for day, operation, _, _, _, total in ROWS:
        iso = "-".join(reversed(day.split("/")))
        kind = broker.OPERATIONS[operation]
        assert cash[iso, kind] == pytest.approx(-total if kind == "compra" else total)


def test_costs_and_withholding_in_euros_only(tmp_path, ledger):
    by_key = {(m.type, m.ticker): m for m in load(tmp_path, ledger).new}
    assert by_key["compra", "BBB.MC"].fee == pytest.approx(4.34)
    assert by_key["compra", "MMM"].fee == 0 and "87,79" in by_key["compra", "MMM"].note
    assert by_key["dividendo", "MMM"].amount == 0.28
    assert by_key["dividendo", "AAA.MC"].tax == pytest.approx(17.1)


def test_repeating_and_newer_window_add_only_what_is_new(tmp_path, ledger):
    load(tmp_path, ledger)
    before = len(ledger.events())
    assert load(tmp_path, ledger).new == []
    # Un Excel posterior ya no trae las primeras filas y añade una nueva.
    newer = [("20/12/2026", "COMPRA", "TEXTIL", 1, 50, 53.05), *ROWS[:-2]]
    assert [m.shares for m in load(tmp_path, ledger, newer).new] == [1]
    assert len(ledger.events()) == before + 1


def test_unknown_cost_can_be_completed_and_reimported(tmp_path, ledger):
    book = load(tmp_path, ledger).book
    assert book.realized == {} and book.uncosted == {2026: pytest.approx(595)}
    seqs = [e["seq"] for e, m in ledger.movements() if m.type in ("inicial", "alta")]
    for seq in seqs:
        ledger.set_cost(seq, 10)
    ledger.verify()
    plan = load(tmp_path, ledger)
    assert plan.new == [] and plan.book.uncosted == {}
    assert plan.book.realized == {2026: pytest.approx(295)}


def test_mismatch_is_reported(tmp_path, ledger):
    rows = [*ROWS[:2], ("10/07/2026", "DIVIDENDO", "ELÉCTRICA", 95, 1, 76.95), *ROWS[3:]]
    assert "95 títulos" in load(tmp_path, ledger, rows).warnings[0]


@pytest.mark.parametrize(("row", "message"), [
    (("01/01/2026", "COMPRA", "NUEVA SA", 1, 1, 5), "NUEVA SA"),
    (("01/01/2026", "CANJE", "TEXTIL", 1, 1, 5), "CANJE"),
    (("ayer", "COMPRA", "TEXTIL", 1, 1, 5), "Fila 15")])
def test_unknown_rows_stop_everything(tmp_path, ledger, row, message):
    with pytest.raises(MovementError, match=message):
        load(tmp_path, ledger, [*ROWS, row])
    assert ledger.events() == []


def test_command_asks_and_updates_universe(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    write(tmp_path / "Broker.xlsx")
    (tmp_path / "valores_ing.csv").write_text(
        "# x\nvalor;ticker\nELECTRICA;AAA.MC\nTEXTIL;BBB.MC\nMINERA;MMM\n")
    (tmp_path / "universo.csv").write_text("ticker,name\nAAA.MC,A\n")
    monkeypatch.setattr("builtins.input", lambda _: "n")
    with pytest.raises(SystemExit, match="No se ha guardado"):
        cli.main(["importar-ing"])
    assert not (tmp_path / "registro").exists()
    monkeypatch.setattr("builtins.input", lambda _: "s")
    cli.main(["importar-ing"])
    assert "Falta el coste de AAA.MC" in capsys.readouterr().out
    spec = realdata.read_universe_spec(tmp_path / "universo.csv")
    assert spec["ticker"].tolist() == ["AAA.MC", "BBB.MC", "MMM"]

    client = TestClient(web.create_app(tmp_path), base_url="http://localhost")
    assert "Falta el coste" in client.get("/").text and "595,00 €" in client.get("/").text
    assert client.post("/movimientos/0/coste", data={"price": "0"}).status_code == 400
    assert "Coste guardado" in client.post("/movimientos/0/coste", data={"price": "9,5"}).text
