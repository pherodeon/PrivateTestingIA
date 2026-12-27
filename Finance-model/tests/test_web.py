"""Movimientos, contabilidad FIFO y recorrido completo de la web."""

import json
import os
import time
from datetime import date

import pandas as pd
import pytest
from fake_market import FakeYahoo
from fastapi.testclient import TestClient

from inversion_mensual import realdata, web
from inversion_mensual.config import load_env
from inversion_mensual.ledger import Ledger
from inversion_mensual.movements import (
    Movement,
    MovementError,
    build,
    compute_book,
    from_csv,
    parse_number,
    quarter_trades,
    to_csv,
)


def buy(day, shares, price, fee=0.0, ticker="AAA.MC", tax=0.0):
    return Movement(day, "compra", ticker, shares, price, fee=fee, tax=tax)


def sell(day, shares, price, fee=0.0, ticker="AAA.MC"):
    return Movement(day, "venta", ticker, shares, price, fee=fee)


@pytest.mark.parametrize(("text", "value"), [
    ("1234.56", 1234.56), ("1234,56", 1234.56), ("1.234,56", 1234.56), ("1,234.56", 1234.56),
    ("8.315", 8.315), ("12 €", 12), ("", 0), (None, 0)])
def test_parse_number(text, value):
    assert parse_number(text) == pytest.approx(value)


@pytest.mark.parametrize("text", ["abc", "nan", "inf", "1.234.567"])
def test_parse_number_rejects(text):
    with pytest.raises(MovementError):
        parse_number(text)


def test_fifo_with_fees_and_split():
    book = compute_book([
        buy("2025-01-10", 10, 10, fee=10), buy("2025-06-10", 10, 20),
        Movement("2025-07-01", "split", "AAA.MC", 2),
        sell("2026-02-01", 30, 12, fee=5),
        Movement("2026-03-01", "dividendo", "AAA.MC", amount=7, tax=1.33),
        Movement("2026-03-31", "comision", amount=4.84)])
    # 20 a 5,5 € y 10 a 10 €: coste 210. Venta neta 355.
    assert book.realized == {2026: pytest.approx(145)}
    assert book.shares() == {"AAA.MC": pytest.approx(10)}
    assert book.positions["AAA.MC"].cost == pytest.approx(100)
    assert book.dividends == {2026: 7} and book.fees[2026] == pytest.approx(9.84)


def test_cannot_sell_before_buying():
    with pytest.raises(MovementError, match="solo había"):
        compute_book([buy("2026-02-01", 5, 10), sell("2026-01-01", 5, 10)])


@pytest.mark.parametrize("change", [
    {"type": "regalo"}, {"date": "2999-01-01"}, {"date": "x"}, {"ticker": ""},
    {"ticker": "A/B"}, {"shares": "0"}, {"price": "-3"}, {"fee": "-1"}])
def test_build_rejects(change):
    raw = {"type": "compra", "date": "2026-01-02", "ticker": "san.mc", "shares": "3",
           "price": "4,5"}
    assert build(raw).ticker == "SAN.MC"
    with pytest.raises(MovementError):
        build(raw | change)


def test_csv_round_trip_and_errors():
    items = [buy("2026-01-02", 3, 4.515, fee=3.01), Movement("2026-01-05", "comision", amount=4.84)]
    assert from_csv(to_csv(items)) == items
    assert from_csv("fecha,tipo,ticker,acciones,precio\n02/01/2026,compra,A,1,2.5\n")[0].price == 2.5
    with pytest.raises(MovementError, match="Línea 2"):
        from_csv("fecha;tipo\n2026-01-01;compra\n")


def test_quarter_trades_counts_only_trades_in_quarter():
    items = [buy("2026-09-30", 1, 1), buy("2026-10-01", 1, 1), sell("2026-12-01", 1, 1),
             Movement("2026-11-01", "dividendo", "A", amount=1)]
    assert quarter_trades(items, date(2026, 12, 24)) == 2


def test_load_env_does_not_override(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAVE_A", "real")
    monkeypatch.delenv("CLAVE_B", raising=False)
    monkeypatch.setenv("CLAVE_B", "x")
    monkeypatch.delenv("CLAVE_B")
    (tmp_path / ".env").write_text('# nota=1\nCLAVE_A=otra\nCLAVE_B="b"\nVACIA=\n')
    load_env(tmp_path / ".env")
    assert os.environ["CLAVE_A"] == "real" and os.environ["CLAVE_B"] == "b"
    assert "VACIA" not in os.environ
    monkeypatch.delenv("CLAVE_B")


# --- Web ----------------------------------------------------------------------------------

@pytest.fixture
def client(tmp_path):
    (tmp_path / "universo.csv").write_text("# nota\nticker,name\nAAA.MC,Triple A\n",
                                           encoding="utf-8")
    return TestClient(web.create_app(tmp_path), base_url="http://localhost")


def form(**changes):
    return {"type": "compra", "date": "2026-01-02", "ticker": "AAA.MC", "shares": "10",
            "price": "8,5", "fee": "3,09"} | changes


def test_add_list_and_void(client, tmp_path):
    assert client.post("/movimientos", data=form()).status_code == 200
    ledger = Ledger(tmp_path / "registro" / "ledger.jsonl")
    assert ledger.holdings() == {"AAA.MC": 10}
    assert "Triple A" in client.get("/").text and "88,09 €" in client.get("/").text
    client.post("/movimientos/0/anular")
    assert ledger.holdings() == {} and "Anulado" in client.get("/movimientos").text
    ledger.verify()
    assert client.post("/movimientos/0/anular").status_code == 400


def test_errors_keep_the_form_and_write_nothing(client, tmp_path):
    answer = client.post("/movimientos", data=form(type="venta", note="<b>hola"))
    assert answer.status_code == 400 and "solo había 0" in answer.text
    assert "&lt;b&gt;hola" in answer.text and "<b>hola" not in answer.text
    assert not (tmp_path / "registro" / "ledger.jsonl").exists()


def test_void_of_a_sold_purchase_is_rejected(client):
    client.post("/movimientos", data=form())
    client.post("/movimientos", data=form(type="venta", date="2026-02-02"))
    assert client.post("/movimientos/0/anular").status_code == 400


def test_duplicate_needs_confirmation(client, tmp_path):
    client.post("/movimientos", data=form())
    assert client.post("/movimientos", data=form()).status_code == 400
    client.post("/movimientos", data=form(repeat="1"))
    assert Ledger(tmp_path / "registro" / "ledger.jsonl").holdings() == {"AAA.MC": 20}


def test_import_is_atomic_and_skips_repeated(client, tmp_path):
    client.post("/movimientos", data=form())
    exported = client.get("/movimientos.csv").content

    def send(content):
        return client.post("/movimientos/importar", files={"archivo": ("m.csv", content)})

    more = exported.decode("utf-8-sig") + "2026-03-01;venta;AAA.MC;4;9;;;;\r\n"
    assert "1 movimientos importados" in send(more.encode()).text
    ledger = Ledger(tmp_path / "registro" / "ledger.jsonl")
    assert ledger.holdings() == {"AAA.MC": 6}
    assert send((more + "2026-04-01;venta;AAA.MC;99;9;;;;\r\n").encode()).status_code == 400
    assert ledger.holdings() == {"AAA.MC": 6}


def test_foreign_origin_and_host_are_rejected(client, tmp_path):
    assert client.post("/movimientos", data=form(),
                       headers={"origin": "https://malo.example"}).status_code == 403
    assert client.get("/", headers={"host": "malo.example"}).status_code == 400
    assert client.get("/informes/..%2Fconfig").status_code == 404
    assert not (tmp_path / "registro").exists()


def test_damaged_ledger_blocks_writes(client, tmp_path):
    client.post("/movimientos", data=form())
    path = tmp_path / "registro" / "ledger.jsonl"
    event = json.loads(path.read_text(encoding="utf-8"))
    event["data"]["shares"] = 99
    path.write_text(json.dumps(event) + "\n", encoding="utf-8")
    assert "dañado o alterado" in client.get("/").text
    assert client.post("/movimientos", data=form(date="2026-01-03")).status_code == 400


def test_results_page(client, tmp_path):
    text = client.get("/resultados").text
    assert "Todavía no hay propuestas" in text and "Hacen falta movimientos" in text
    ledger = Ledger(tmp_path / "registro" / "ledger.jsonl")
    for month in ("2024-01", "2024-12"):
        ledger.add_journal(month, "AAA.MC", "calma", 3)
        ledger._append("proposal", month, {"orders": [{"ticker": "BBB.MC", "notional": 100.0}]})
    assert "Aún sin medir" in client.get("/resultados").text

    (tmp_path / "config.toml").write_text('[rules]\nbenchmark_ticker = "IWDA.AS"\n')
    dates = pd.to_datetime(["2024-01-31", "2024-12-31", "2025-01-31"])
    (tmp_path / "datos").mkdir()
    pd.DataFrame([
        {"date": d, "ticker": k, "close": v, "tri": v}
        for k, values in {"AAA.MC": (10, 10, 9), "BBB.MC": (10, 10, 12.5),
                          "IWDA.AS": (10, 10, 11)}.items() for d, v in zip(dates, values)
    ]).to_parquet(tmp_path / "datos" / "prices.parquet")
    text = client.get("/resultados").text
    assert "<b>BBB.MC</b> +25,0%" in text and "<b>AAA.MC</b> -10,0%" in text
    assert "Provisional: mes 1 de 12" in text and "Llevas 1 mes completo" in text
    client.post("/movimientos", data=form(date="2025-01-10", price="10", fee="0"))
    chart = client.get("/resultados").text
    assert 'id="points"' in chart and "Empieza tu cartera" in chart
    assert "Gana al ETF en 1 de 1" in text and "No hay precios de" not in text
    (tmp_path / "config.toml").write_text('[rules]\nbenchmark_ticker = "OTRO"\n')
    assert "No hay precios de OTRO" in client.get("/resultados").text


def test_results_groups_have_their_own_line(client, tmp_path):
    client.post("/movimientos", data=form(type="inicial", date="2025-01-10"))
    client.post("/movimientos", data=form(date="2025-02-28", ticker="BBB.MC", price="10", fee="0"))
    client.post("/movimientos", data=form(type="comision", date="2025-02-28", ticker="",
                                          amount="50"))
    (tmp_path / "datos").mkdir()
    pd.DataFrame([
        {"date": pd.Timestamp(d), "ticker": k, "close": v, "tri": v}
        for k, values in {"AAA.MC": (10, 30, 30, 30), "BBB.MC": (10, 10, 10, 11),
                          "ETF": (100, 200, 200, 210)}.items()
        for d, v in zip(("2024-12-31", "2025-01-31", "2025-02-28", "2025-03-31"), values)
    ]).to_parquet(tmp_path / "datos" / "prices.parquet")
    config = tmp_path / "config.toml"
    config.write_text('[rules]\nbenchmark_ticker = "ETF"\n', encoding="utf-8")
    assert "Ver grupos de valores" in client.get("/resultados").text

    config.write_text('[rules]\nbenchmark_ticker = "ETF"\n[results.groups]\n'
                      '"Sin A" = { exclude = ["aaa.mc"] }\n"Solo A" = { include = ["AAA.MC"] }\n'
                      '"Errata" = { include = ["ZZZ"] }\n', encoding="utf-8")
    text = client.get("/resultados").text
    points = json.loads(text.split('id="points">')[1].split("</script>")[0])
    lines = {s["name"]: s["values"][-4:] for s in points["series"]}
    assert list(lines) == ["Tu cartera", "ETF", "Sin A", "Solo A", "Errata"]
    # La comisión general solo resta en el total. «Sin A» empieza con su primera compra.
    assert lines["Solo A"] == pytest.approx([0, 2, 2, 2])
    assert lines["Sin A"][0] is None and lines["Sin A"][1:] == pytest.approx([0, 0, 0.1])
    assert lines["Errata"] == [None] * 4 and "Sin movimientos: ZZZ" in text
    row = text.split("</i> Sin A")[1].split("</tr>")[0]
    assert "enero de 2025" in row and "+10,0%" in row and "+5,0%" in row

    config.write_text('[results.groups]\n"Mal" = ["AAA.MC"]\n', encoding="utf-8")
    answer = client.get("/resultados")
    assert answer.status_code == 400 and "Revisa config.toml" in answer.text


def test_add_to_universe(client, tmp_path):
    client.post("/movimientos", data=form(ticker="NEW.PA"))
    assert "Añadir al universo" in client.get("/").text
    client.post("/universo", data={"ticker": "NEW.PA"})
    client.post("/universo", data={"ticker": "NEW.PA"})
    spec = realdata.read_universe_spec(tmp_path / "universo.csv")
    assert spec["ticker"].tolist() == ["AAA.MC", "NEW.PA"]


def wait(client):
    for _ in range(600):
        state = client.get("/api/tarea").json()
        if state["status"] != "en curso":
            return state
        time.sleep(0.1)
    raise AssertionError("la tarea no termina")


def test_full_month_through_the_web(tmp_path, monkeypatch):
    today = pd.Timestamp.now().normalize()
    month = today.strftime("%Y-%m")
    fake = FakeYahoo(end=str(today.date() if today.day_of_week < 5 else
                             (today - pd.offsets.BDay(1)).date()))
    monkeypatch.setattr(realdata, "YahooClient", lambda cfg: fake)
    monkeypatch.delenv("FRED_API_KEY", raising=False)
    (tmp_path / "universo.csv").write_text("ticker\n" + "\n".join(fake.specs) + "\n")
    (tmp_path / "config.toml").write_text(
        '[rules]\nbenchmark_ticker = "IWDA.AS"\nconviction_hurdle = 0.1\n')
    client = TestClient(web.create_app(tmp_path), base_url="http://localhost")
    client.post("/movimientos", data=form(type="inicial"))

    client.post("/actualizar")
    assert wait(client)["status"] == "terminada"
    if month not in web.latest_prices(web.Paths(tmp_path))[1]:
        pytest.skip("mes sin día hábil todavía")
    client.post("/proponer", data={"cash": "0"})
    assert "Falta el diario" in wait(client)["message"]
    client.post("/diario", data={"ticker": "aaa.mc", "emotion": "calma", "conviction": 2})
    client.post("/proponer", data={"cash": "0"})
    state = wait(client)
    assert state["status"] == "terminada", state

    ledger = Ledger(tmp_path / "registro" / "ledger.jsonl")
    order = ledger.find("proposal", month)["data"]["orders"][0]
    assert order["ticker"] in client.get("/decision").text
    assert client.get(f"/informes/{month}").status_code == 200
    answer = client.post("/movimientos", data=form(
        date=str(today.date()), ticker=order["ticker"], shares=str(order["shares"]),
        price=str(order["price"]), plan=month))
    assert answer.status_code == 200
    assert ledger.events()[-1]["kind"] == "execution"
    assert ledger.events()[-1]["data"]["override"] is False
    ledger.verify()
