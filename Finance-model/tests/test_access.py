"""Acceso desde la red local: quién entra, con qué clave y quién no."""

import pytest
from fastapi.testclient import TestClient

from inversion_mensual import access, web

LAN = "http://192.168.1.10:8765"


@pytest.fixture
def app(tmp_path):
    (tmp_path / "universo.csv").write_text("ticker\nAAA.MC\n")
    return web.create_app(tmp_path, network=True)


def visitor(app, ip="192.168.1.50", base=LAN):
    return TestClient(app, base_url=base, client=(ip, 5000))


def key(tmp_path):
    return access.Access(tmp_path / "acceso.json").key


def test_remote_needs_key_everywhere(app, tmp_path):
    remote = visitor(app)
    for path in ("/", "/movimientos", "/movimientos.csv", "/decision", "/acceso",
                 "/informes/2026-12"):
        answer = remote.get(path, follow_redirects=False)
        assert answer.status_code == 303 and answer.headers["location"] == "/entrar"
    assert remote.get("/api/tarea").status_code == 401
    remote.post("/movimientos", data={"type": "comision", "date": "2026-01-01", "amount": "1"})
    assert not (tmp_path / "registro").exists()


def test_login_logout_and_key_never_shown_remotely(app, tmp_path):
    remote = visitor(app)
    assert remote.post("/entrar", data={"clave": "mala"}).status_code == 401
    assert "Cartera" in remote.post("/entrar", data={"clave": key(tmp_path).upper()}).text
    assert key(tmp_path) not in remote.get("/acceso").text
    remote.post("/salir")
    assert remote.get("/", follow_redirects=False).status_code == 303


def test_local_enters_without_key_and_sees_it(app, tmp_path):
    local = visitor(app, "127.0.0.1", "http://127.0.0.1:8765")
    assert key(tmp_path) in local.get("/acceso").text


def test_local_proxy_or_forwarded_header_is_not_local(app):
    proxy = visitor(app, "127.0.0.1", LAN)
    assert proxy.get("/", follow_redirects=False).status_code == 303
    forged = visitor(app).get("/", headers={"x-forwarded-for": "127.0.0.1", "host": "localhost"},
                              follow_redirects=False)
    assert forged.status_code == 303


def test_public_address_and_foreign_host_rejected(app):
    assert visitor(app, "8.8.8.8").get("/entrar").status_code == 403
    assert visitor(app, base="http://malo.example").get("/entrar").status_code == 400


def test_too_many_attempts_block_only_that_device(app, tmp_path):
    bad = visitor(app)
    for _ in range(access.MAX_FAILURES):
        assert bad.post("/entrar", data={"clave": "x"}).status_code == 401
    assert bad.post("/entrar", data={"clave": key(tmp_path)}).status_code == 429
    good = visitor(app, "192.168.1.51")
    assert good.post("/entrar", data={"clave": key(tmp_path)}).status_code == 200


def test_sessions_expire_and_cannot_be_forged(tmp_path, monkeypatch):
    first = access.Access(tmp_path / "a.json")
    cookie = first.new_session()
    assert access.Access(tmp_path / "a.json").valid_session(cookie)  # Sobrevive al reinicio.
    assert not access.Access(tmp_path / "b.json").valid_session(cookie)
    for bad in (None, "", "x", "9999999999.", "9999999999.ñ", "²." + "0" * 64):
        assert not first.valid_session(bad)
    now = access.time.time()
    monkeypatch.setattr(access.time, "time", lambda: now + 91 * 86_400)
    assert not first.valid_session(cookie)


def test_without_network_nothing_changes(tmp_path):
    app = web.create_app(tmp_path)
    assert visitor(app, "127.0.0.1", "http://localhost").get("/").status_code == 200
    assert visitor(app).get("/").status_code == 400
    assert not (tmp_path / "acceso.json").exists()


@pytest.mark.parametrize(("header", "name"), [
    ("192.168.1.10:8765", "192.168.1.10"), ("localhost", "localhost"), ("[::1]:80", "::1")])
def test_host_name(header, name):
    assert access.host_name(header) == name
