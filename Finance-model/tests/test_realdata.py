"""Adaptador a Yahoo Finance y FRED, probado con respuestas simuladas."""

import dataclasses

import numpy as np
import pandas as pd
import pytest
import requests
from fake_market import FX, FakeYahoo, default_specs

from inversion_mensual import cli, realdata, sources
from inversion_mensual.config import Config, DataConfig, RulesConfig, load_config
from inversion_mensual.data import load_bundle
from inversion_mensual.ledger import Ledger

TODAY = pd.Timestamp("2026-12-07")


def pick(frame, **conditions):
    """Filtro por igualdad. pandas 3 no compara fechas con cadenas dentro de query()."""
    mask = pd.Series(True, index=frame.index)
    for column, value in conditions.items():
        if column in ("date", "period_end", "available_date"):
            value = pd.Timestamp(value)
        mask &= frame[column] == value
    return frame.loc[mask]


def write_spec(path, tickers, extra=""):
    lines = ["# comentario", "ticker,country,sector,name,asset_type,currency,end_date"]
    lines += [f"{t},,,,,," for t in tickers]
    path.write_text("\n".join(lines) + extra + "\n", encoding="utf-8")
    return path


@pytest.fixture
def cfg():
    return Config(rules=RulesConfig(benchmark_ticker="IWDA.AS", conviction_hurdle=0.1))


@pytest.fixture
def updated(tmp_path, cfg):
    client = FakeYahoo()
    spec = write_spec(tmp_path / "universo.csv", client.specs)
    result = realdata.update(spec, tmp_path / "datos", cfg, client, TODAY, fred_api_key=None)
    return client, result, load_bundle(tmp_path / "datos")


def test_contract_is_valid_and_month_ends_align(updated):
    _, result, bundle = updated
    assert set(result.quality["status"]) <= {"ok", "aviso"}
    assert not bundle.prices.duplicated(["date", "ticker"]).any()
    assert (bundle.prices["date"] == bundle.prices["date"] + pd.offsets.MonthEnd(0)).all()
    last = bundle.prices.groupby("ticker")["date"].max()
    assert (last == pd.Timestamp("2026-12-31")).all()  # Zúrich sin el último día, igual mes.


def test_pence_and_fx_conversion(updated):
    client, _, bundle = updated
    history = client.history("BBB.L", "2012-01-01")
    raw = history.loc[history.index.tz_localize(None) <= "2024-06-30", "Close"].iloc[-1]
    row = pick(bundle.prices, ticker="BBB.L", date="2024-06-30").iloc[0]
    assert row["close"] == pytest.approx(raw * 0.01 / FX["GBP"])

    chf = client.history("CCC.SW", "2012-01-01")
    raw = chf.loc[chf.index.tz_localize(None) <= "2024-06-30", "Adj Close"].iloc[-1]
    row = pick(bundle.prices, ticker="CCC.SW", date="2024-06-30").iloc[0]
    assert row["tri"] == pytest.approx(raw / FX["CHF"])


def test_fundamentals_converted_from_financial_currency(updated):
    client, _, bundle = updated
    raw = client.statements("BBB.L")["income"].loc["TotalRevenue", pd.Timestamp("2024-12-31")]
    row = pick(bundle.fundamentals, ticker="BBB.L", period_end="2024-12-31").iloc[0]
    assert row["revenue"] == pytest.approx(raw / FX["USD"])


def test_split_adjusts_older_share_counts(updated):
    _, result, bundle = updated
    shares = pick(bundle.fundamentals, ticker="AAA.MC")["shares_out"]
    assert (shares == 2e8).all()
    assert result.quality.set_index("ticker").loc["AAA.MC", "shares_ratio"] == pytest.approx(1.0)


def test_empty_oldest_period_dropped_and_fallbacks(updated):
    _, _, bundle = updated
    f = bundle.fundamentals
    assert f["period_end"].min() == pd.Timestamp("2022-12-31")
    no_dividends = pick(f, ticker="CCC.SW")
    assert (no_dividends["dividends"] == 0).all()
    assert no_dividends["fcf"].notna().all()  # Flujo operativo más capex.
    assert (f["dividends"] >= 0).all()


def test_publication_date_is_legal_deadline_for_old_reports(updated):
    _, _, bundle = updated
    f = bundle.fundamentals
    assert (f["available_date"] == f["period_end"] + pd.Timedelta(days=120)).all()


def test_universe_mapping(updated):
    _, _, bundle = updated
    u = bundle.universe.set_index("ticker")
    assert u.loc["IWDA.AS", "asset_type"] == "etf"
    assert u.loc["BANK.MC", "sector"] == "Financials"
    assert u.loc["AAA.MC", "country"] == "ES" and u.loc["BBB.L", "country"] == "GB"


def test_pretty_labels_give_same_result(tmp_path, cfg):
    specs = {k: v for k, v in default_specs(0).items() if k in ("AAA.MC", "IWDA.AS")}
    results = []
    for pretty in (False, True):
        client = FakeYahoo(specs=specs, pretty=pretty)
        spec = write_spec(tmp_path / f"u{pretty}.csv", specs)
        realdata.update(spec, tmp_path / f"d{pretty}", cfg, client, TODAY)
        results.append(load_bundle(tmp_path / f"d{pretty}").fundamentals)
    pd.testing.assert_frame_equal(results[0], results[1])
    assert results[0]["ebit"].notna().all()


def test_overrides_from_spec(tmp_path, cfg):
    specs = {k: v for k, v in default_specs(0).items() if k in ("AAA.MC", "IWDA.AS")}
    spec = tmp_path / "u.csv"
    spec.write_text("ticker,country,sector,name\nAAA.MC, NL ,Industrials,Mi nombre\n"
                    "IWDA.AS,,,\n", encoding="utf-8")
    realdata.update(spec, tmp_path / "d", cfg, FakeYahoo(specs=specs), TODAY)
    row = load_bundle(tmp_path / "d").universe.set_index("ticker").loc["AAA.MC"]
    assert (row["country"], row["name"]) == ("NL", "Mi nombre")


def test_failing_ticker_is_reported_not_fatal(tmp_path, cfg):
    client = FakeYahoo(failing=("E01.PA",))
    spec = write_spec(tmp_path / "u.csv", client.specs)
    result = realdata.update(spec, tmp_path / "d", cfg, client, TODAY)
    quality = result.quality.set_index("ticker")
    assert quality.loc["E01.PA", "status"] == "error"
    assert "E01.PA" not in set(load_bundle(tmp_path / "d").universe["ticker"])
    assert (quality.drop("E01.PA")["status"] != "error").all()


def test_missing_currency_requires_override(tmp_path, cfg):
    specs = default_specs(0)
    del specs["CCC.SW"]["currency"]
    client = FakeYahoo(specs=specs)
    spec = write_spec(tmp_path / "u.csv", specs)
    result = realdata.update(spec, tmp_path / "d", cfg, client, TODAY)
    assert "moneda" in result.quality.set_index("ticker").loc["CCC.SW", "notes"]


def test_accumulation_keeps_history_point_in_time(tmp_path, cfg):
    spec = write_spec(tmp_path / "u.csv", default_specs(0))
    out = tmp_path / "d"
    realdata.update(spec, out, cfg, FakeYahoo(), TODAY)
    first = load_bundle(out).fundamentals

    # Tres meses después: llega el ejercicio 2026 y AAA reexpresa el EBIT de 2025.
    later = pd.Timestamp("2027-03-10")
    client = FakeYahoo(end="2027-03-10", extra_period=True, ebit_bump={"AAA.MC": 1.05})
    realdata.update(spec, out, cfg, client, later)
    second = load_bundle(out).fundamentals

    new = pick(second, period_end="2026-12-31")
    assert (new["available_date"] == later).all()
    aaa = pick(second, ticker="AAA.MC", period_end="2025-12-31")
    assert len(aaa) == 2 and set(aaa["available_date"]) == {pd.Timestamp("2026-04-30"), later}
    others = second.loc[(second["ticker"] != "AAA.MC")
                        & (second["period_end"] <= pd.Timestamp("2025-12-31"))]
    assert len(others) == len(first.loc[first["ticker"] != "AAA.MC"])

    # Visto desde antes de la reexpresión, se lee la cifra original.
    view = load_bundle(out).asof(pd.Timestamp("2027-02-28")).fundamentals
    seen = pick(view, ticker="AAA.MC", period_end="2025-12-31")
    original = pick(first, ticker="AAA.MC", period_end="2025-12-31")
    assert seen["ebit"].tolist() == original["ebit"].tolist()


def test_rerun_same_day_adds_nothing(tmp_path, cfg):
    spec = write_spec(tmp_path / "u.csv", default_specs(0))
    out = tmp_path / "d"
    realdata.update(spec, out, cfg, FakeYahoo(), TODAY)
    before = load_bundle(out).fundamentals
    realdata.update(spec, out, cfg, FakeYahoo(), TODAY)
    pd.testing.assert_frame_equal(before, load_bundle(out).fundamentals)


def test_warnings_for_benchmark_macro_and_survivorship(tmp_path):
    specs = {k: v for k, v in default_specs(0).items() if k == "AAA.MC"}
    spec = write_spec(tmp_path / "u.csv", specs)
    result = realdata.update(spec, tmp_path / "d", Config(), FakeYahoo(specs=specs), TODAY)
    text = " ".join(result.warnings)
    assert "ETF_GLOBAL" in text and "FRED_API_KEY" in text and "supervivencia" in text


def test_macro_fetcher_used_with_key(tmp_path, cfg):
    specs = {k: v for k, v in default_specs(0).items() if k in ("AAA.MC", "IWDA.AS")}
    spec = write_spec(tmp_path / "u.csv", specs)
    seen = {}

    def fetcher(config, key):
        seen["key"] = key
        frame = pd.DataFrame({"series": ["VIXCLS"], "date": [pd.Timestamp("2026-11-30")],
                              "available_date": [pd.Timestamp("2026-12-01")], "value": [15.0]})
        return frame, ["aviso de prueba"]

    result = realdata.update(spec, tmp_path / "d", cfg, FakeYahoo(specs=specs), TODAY,
                             fred_api_key="clave", macro_fetcher=fetcher)
    assert seen["key"] == "clave" and "aviso de prueba" in result.warnings
    assert len(load_bundle(tmp_path / "d").macro) == 1


class _Response:
    def __init__(self, payload):
        self._payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self._payload


def test_fetch_macro_vintages_only_for_revised_series(monkeypatch):
    calls = []

    def fake_get(url, timeout, params):
        calls.append(params)
        if params["series_id"] == "BROKEN":
            raise requests.HTTPError("400 Bad Request")
        obs = [{"date": "2024-01-01", "realtime_start": "2024-02-15", "value": "3.1"}]
        return _Response({"observations": obs, "count": 1, "limit": 100000})

    monkeypatch.setattr(sources.requests, "get", fake_get)
    cfg = load_config("config.ejemplo.toml")
    cfg = dataclasses.replace(cfg, sentiment=dataclasses.replace(
        cfg.sentiment, positioning=(*cfg.sentiment.positioning, ("BROKEN", 1, "level"))))
    frame, warnings = realdata.fetch_macro(cfg, "clave")

    by_series = {p["series_id"]: p for p in calls}
    assert "realtime_start" in by_series["CPIAUCSL"]
    assert "realtime_start" not in by_series["VIXCLS"]
    vix = pick(frame, series="VIXCLS").iloc[0]
    cpi = pick(frame, series="CPIAUCSL").iloc[0]
    assert vix["available_date"] == pd.Timestamp("2024-01-02")
    assert cpi["available_date"] == pd.Timestamp("2024-02-15")
    assert any("BROKEN" in w for w in warnings)
    assert len(by_series) == len(realdata.macro_series(cfg))


def test_merge_never_brings_dates_forward():
    cfg = DataConfig()
    fresh = pd.DataFrame({"ticker": ["A"], "period_end": [pd.Timestamp("2026-12-31")],
                          **{f: [1.0] for f in realdata.NUMERIC_FIELDS}})
    merged = realdata.merge_fundamentals(None, fresh, pd.Timestamp("2027-02-10"), cfg)
    assert merged["available_date"].iloc[0] == pd.Timestamp("2027-02-10")
    merged = realdata.merge_fundamentals(None, fresh, pd.Timestamp("2027-09-01"), cfg)
    assert merged["available_date"].iloc[0] == pd.Timestamp("2027-04-30")


def test_cli_real_data_cycle(tmp_path, monkeypatch):
    client = FakeYahoo()
    monkeypatch.setattr(realdata, "YahooClient", lambda cfg: client)
    monkeypatch.delenv("FRED_API_KEY", raising=False)
    monkeypatch.setattr(realdata.pd.Timestamp, "now", classmethod(lambda cls, tz=None: TODAY))
    spec = write_spec(tmp_path / "universo.csv", client.specs)
    config = tmp_path / "config.toml"
    config.write_text('[rules]\nbenchmark_ticker = "IWDA.AS"\nconviction_hurdle = 0.1\n',
                      encoding="utf-8")
    data = tmp_path / "datos"
    registry = str(tmp_path / "ledger.jsonl")

    cli.main(["actualizar", "--config", str(config), "--universo", str(spec),
              "--datos", str(data)])
    assert (data / "calidad.csv").exists() and (data / "descargas" / "2026-12-07.json").exists()

    cli.main(["diario", "--registro", registry, "--mes", "2026-12", "--ticker", "AAA.MC",
              "--emocion", "calma", "--conviccion", "2"])
    cli.main(["proponer", "--datos", str(data), "--config", str(config), "--registro", registry,
              "--fotos", str(tmp_path / "fotos"), "--informes", str(tmp_path / "inf"),
              "--cartera", str(tmp_path / "no.csv")])
    proposal = Ledger(registry).find("proposal", "2026-12")
    orders = proposal["data"]["orders"]
    assert orders and orders[0]["ticker"] in client.specs
    assert orders[0]["total"] <= 200 + 1e-6
    html = (tmp_path / "inf" / "2026-12.html").read_text(encoding="utf-8")
    assert "Decisión de 2026-12" in html and np.isfinite(orders[0]["price"])


def test_unit_checks_flag_bad_currency_or_market_cap(tmp_path, cfg):
    specs = default_specs(2)
    specs["E00.PA"]["cap_error"] = 100.0
    client = FakeYahoo(specs=specs)
    spec = write_spec(tmp_path / "u.csv", specs)
    quality = realdata.update(spec, tmp_path / "d", cfg, client, TODAY).quality.set_index("ticker")
    assert "capitalización no cuadra" in quality.loc["E00.PA", "notes"]
    # El simulador cotiza BBB.L a 40 peniques: sus ratios son absurdos y deben señalarse.
    assert "ratios extremos" in quality.loc["BBB.L", "notes"]
    assert quality.loc["AAA.MC", "notes"] == "" and quality.loc["E01.PA", "notes"] == ""
