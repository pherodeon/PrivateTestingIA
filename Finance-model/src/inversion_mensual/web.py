"""Interfaz web local: movimientos, cartera y ciclo mensual.

Por defecto escucha solo en este ordenador (127.0.0.1) y no pide clave. Con ``network`` atiende
también a la red local: los demás equipos necesitan la clave de ``access.py``. Las reglas viven en ``ledger.py`` y ``cli.propose_month``; aquí no se decide nada.
"""

from __future__ import annotations

import json
import logging
import math
import os
import re
import socket
import sys
import threading
import urllib.request
import webbrowser
from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlencode, urlsplit

import pandas as pd
from fastapi import FastAPI, Form, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates

from . import __version__, realdata
from .access import (
    COOKIE,
    SESSION_DAYS,
    Access,
    host_allowed,
    host_name,
    is_loopback,
    is_private,
    lan_ip,
)
from .cli import propose_month
from .config import load_config, load_env
from .data import monthly_matrix
from .ledger import EMOTIONS, Ledger, LedgerError, journal_scorecard, scorecard_summary
from .movements import (
    KINDS,
    TICKER,
    Movement,
    MovementError,
    build,
    compute_book,
    from_csv,
    parse_number,
    quarter_trades,
    to_csv,
)
from .performance import Performance, compute_performance

log = logging.getLogger("inversion_mensual.web")
MAX_CSV_BYTES = 2_000_000
AUTO_UPDATE_DAYS = 7
MIN_HISTORY_MONTHS = 24  # La gráfica de resultados abarca siempre dos años cerrados o más.
MONTHS = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
          "septiembre", "octubre", "noviembre", "diciembre")


@dataclass(frozen=True)
class Paths:
    root: Path

    @property
    def config(self) -> Path:
        return self.root / "config.toml"

    @property
    def universe(self) -> Path:
        return self.root / "universo.csv"

    @property
    def data(self) -> Path:
        return self.root / "datos"

    @property
    def ledger(self) -> Path:
        return self.root / "registro" / "ledger.jsonl"

    @property
    def reports(self) -> Path:
        return self.root / "informes"

    @property
    def holdings_csv(self) -> Path:
        return self.root / "cartera.csv"


@dataclass
class Job:
    """Una sola tarea larga a la vez, en segundo plano."""

    name: str = ""
    status: str = "parada"  # parada | en curso | terminada | error
    message: str = ""
    details: list[str] = field(default_factory=list)
    finished: str = ""
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def start(self, name: str, work: Callable[[], tuple[str, list[str]]]) -> bool:
        with self._lock:
            if self.status == "en curso":
                return False
            self.name, self.status, self.message, self.details = name, "en curso", "", []
        threading.Thread(target=self._run, args=(work,), daemon=True, name=name).start()
        return True

    def _run(self, work: Callable[[], tuple[str, list[str]]]) -> None:
        try:
            message, details = work()
            status = "terminada"
        except (Exception, SystemExit) as error:
            log.exception("Tarea %s", self.name)
            status, message, details = "error", str(error) or type(error).__name__, []
        with self._lock:
            self.message, self.details, self.status = message, details, status
            self.finished = datetime.now().strftime("%d/%m/%Y %H:%M")

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {"name": self.name, "status": self.status, "message": self.message,
                    "details": self.details, "finished": self.finished}


# --- Formato ------------------------------------------------------------------------------

def eur(value: float | None, sign: bool = False) -> str:
    if value is None or pd.isna(value):
        return "—"
    text = f"{value:+,.2f}" if sign else f"{value:,.2f}"
    return text.translate(str.maketrans(",.", ".,")) + " €"


def number(value: float | None, decimals: int = 6) -> str:
    if value is None or pd.isna(value):
        return "—"
    text = f"{value:,.{decimals}f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text.translate(str.maketrans(",.", ".,"))


def percent(value: float | None) -> str:
    return "—" if value is None or pd.isna(value) else f"{value:+.1%}".replace(".", ",")


def day(value: str) -> str:
    return "/".join(reversed(value[:10].split("-")))


def month_name(value: str) -> str:
    year, month = value.split("-")
    return f"{MONTHS[int(month) - 1]} de {year}"


# --- Lectura del estado -------------------------------------------------------------------

def last_update(paths: Paths) -> date | None:
    days = [p.stem for p in (paths.data / "descargas").glob("*.json")]
    return max((date.fromisoformat(d) for d in days if re.fullmatch(r"\d{4}-\d\d-\d\d", d)),
               default=None)


def latest_prices(paths: Paths) -> tuple[dict[str, float], str]:
    """Último precio de cada valor y último mes con datos."""
    path = paths.data / "prices.parquet"
    if not path.exists():
        return {}, ""
    prices = pd.read_parquet(path, columns=["date", "ticker", "close"]).sort_values("date")
    last = prices.drop_duplicates("ticker", keep="last").set_index("ticker")["close"]
    return last.astype(float).to_dict(), prices["date"].max().strftime("%Y-%m")


def price_matrices(paths: Paths) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Precio e índice de retorno total, mes × ticker. Vacíos si aún no hay datos."""
    path = paths.data / "prices.parquet"
    if not path.exists():
        return pd.DataFrame(), pd.DataFrame()
    prices = pd.read_parquet(path, columns=["date", "ticker", "close", "tri"])
    return monthly_matrix(prices, "close"), monthly_matrix(prices, "tri")


def universe_names(paths: Paths) -> dict[str, str]:
    if not paths.universe.exists():
        return {}
    spec = realdata.read_universe_spec(paths.universe)
    names = dict(zip(spec["ticker"], spec["name"].astype(object).fillna("")))
    table = paths.data / "universe.parquet"
    if table.exists():
        known = pd.read_parquet(table, columns=["ticker", "name"])
        for ticker, name in zip(known["ticker"], known["name"]):
            if ticker in names and not names[ticker]:
                names[ticker] = name
    return names


def old_holdings(paths: Paths) -> dict[str, float]:
    if not paths.holdings_csv.exists():
        return {}
    frame = pd.read_csv(paths.holdings_csv)
    return dict(zip(frame["ticker"], frame["shares"].astype(float)))


def position_rows(paths: Paths, book: Any, names: dict[str, str]) -> dict[str, Any]:
    prices, data_month = latest_prices(paths)
    rows = []
    for ticker, position in book.positions.items():
        if position.shares <= 1e-9:
            continue
        price = prices.get(ticker)
        value = position.shares * price if price is not None else None
        gain = value - position.cost if value is not None else None
        if math.isnan(position.cost):
            gain = None
        rows.append({"ticker": ticker, "name": names.get(ticker, ""), "shares": position.shares,
                     "average": position.cost / position.shares, "cost": position.cost,
                     "uncosted": math.isnan(position.cost),
                     "price": price, "value": value, "gain": gain,
                     "gain_pct": gain / position.cost if gain is not None else None,
                     "in_universe": ticker in names})
    rows.sort(key=lambda r: -(r["value"] or 0.0))
    priced = [r for r in rows if r["value"] is not None]
    value = sum(r["value"] for r in priced)
    gains = [r["gain"] for r in priced if r["gain"] is not None]
    return {"rows": rows, "value": value if priced else None,
            "gain": sum(gains) if gains else None,
            "uncosted": [r["ticker"] for r in rows if r["uncosted"]],
            "unpriced": len(rows) - len(priced), "data_month": data_month}


# --- Líneas de resultados -----------------------------------------------------------------

def group_movements(movements: list[Movement], rule: dict[str, list[str]]) -> list[Movement]:
    """Movimientos del grupo. Las comisiones sin valor asociado solo cuentan en el total."""
    include = "include" in rule
    tickers = {t.strip().upper() for t in rule["include" if include else "exclude"]}
    return [m for m in movements if m.ticker and (m.ticker in tickers) == include]


def group_unknown(movements: list[Movement], rule: dict[str, list[str]]) -> list[str]:
    """Tickers del grupo que nunca has tenido: suelen ser erratas."""
    owned = {m.ticker for m in movements}
    return sorted({t.strip().upper() for v in rule.values() for t in v} - owned)


def result_line(name: str, own: Performance, total: Performance,
                unknown: list[str] | None = None) -> dict[str, Any]:
    """Una línea del gráfico, alineada con los meses de la cartera completa."""
    by_date = {p.date: p for p in own.points}
    last = own.points[-1] if own.points else None
    gap = (last.portfolio - last.benchmark
           if last and last.portfolio is not None and last.benchmark is not None else None)
    return {"name": name, "unknown": unknown or [], "gap": gap,
            "values": [by_date[p.date].portfolio if p.date in by_date else None
                       for p in total.points],
            "years": {y["year"]: y["portfolio"] for y in own.years()},
            "since": own.start.strftime("%Y-%m") if last else "",
            "total": last.portfolio if last else None,
            "benchmark": last.benchmark if last else None, "value": last.value if last else None}


# --- Aplicación ---------------------------------------------------------------------------

def create_app(root: str | Path, auto_update: bool = False, network: bool = False,
               port: int = 8765) -> FastAPI:
    paths = Paths(Path(root).resolve())
    access = Access(paths.root / "acceso.json") if network else None
    app = FastAPI(title="Inversión mensual", docs_url=None, redoc_url=None, openapi_url=None)
    templates = Jinja2Templates(directory=Path(__file__).parent / "templates")
    templates.env.filters.update(eur=eur, num=number, pct=percent, day=day, month=month_name)
    job = Job()
    write_lock = threading.Lock()
    app.state.job = job

    @contextmanager
    def writing():
        """Un solo escritor. No espera a una propuesta en marcha: congelaría la página."""
        if not write_lock.acquire(timeout=1):
            raise LedgerError("Se está generando la propuesta. Guarda otra vez cuando termine.")
        try:
            yield
        finally:
            write_lock.release()

    def is_local(request: Request) -> bool:
        """Este mismo ordenador. Un proxy local con otro nombre no cuenta como tal."""
        return access is None or (
            is_loopback(request.client.host if request.client else None)
            and host_name(request.headers.get("host", "")) in ("localhost", "127.0.0.1"))

    @app.middleware("http")
    async def guard(request: Request, call_next):
        """Comprueba, por orden, el nombre del servidor, el origen y la clave."""
        if not host_allowed(host_name(request.headers.get("host", "")), network):
            return Response("Dirección no permitida", status_code=400)
        if request.method not in ("GET", "HEAD"):
            origin = request.headers.get("origin")
            site = request.headers.get("sec-fetch-site", "same-origin")
            foreign = origin is not None and urlsplit(origin).netloc != request.headers["host"]
            if foreign or site not in ("same-origin", "none"):
                return Response("Petición de otro origen rechazada", status_code=403)
        if not is_local(request):
            if not is_private(request.client.host if request.client else None):
                return Response("Solo se admite la red local", status_code=403)
            if (request.url.path != "/entrar"
                    and not access.valid_session(request.cookies.get(COOKIE))):
                if request.url.path.startswith("/api/"):
                    return Response("Hace falta la clave", status_code=401)
                return RedirectResponse("/entrar", 303)
        response = await call_next(request)
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Cache-Control"] = "no-store"
        return response

    def config():
        return load_config(paths.config if paths.config.exists() else None)

    def page(request: Request, template: str, status_code: int = 200, **context) -> HTMLResponse:
        integrity = ""
        try:
            Ledger(paths.ledger).verify()
        except (LedgerError, ValueError, KeyError) as error:
            integrity = str(error)
        return templates.TemplateResponse(request, template, {
            "version": __version__, "job": job.snapshot(), "integrity": integrity,
            "notice": request.query_params.get("ok", ""),
            "show_access": network and is_local(request), "remote": not is_local(request),
            **context,
        }, status_code=status_code)

    def go(path: str, **params: str) -> RedirectResponse:
        return RedirectResponse(f"{path}?{urlencode(params)}" if params else path, 303)

    # --- Acceso desde otros equipos

    def login_page(request: Request, error: str = "", status_code: int = 200) -> HTMLResponse:
        return templates.TemplateResponse(request, "entrar.html", {"error": error},
                                          status_code=status_code)

    @app.get("/entrar", response_class=HTMLResponse)
    def login_form(request: Request):
        if is_local(request) or access.valid_session(request.cookies.get(COOKIE)):
            return go("/")
        return login_page(request)

    @app.post("/entrar")
    def login(request: Request, clave: str = Form("")):
        if is_local(request):
            return go("/")
        client = request.client.host
        if access.blocked(client):
            return login_page(request, "Demasiados intentos. Espera diez minutos.", 429)
        if not access.check(client, clave):
            return login_page(request, "La clave no es correcta.", 401)
        response = go("/")
        response.set_cookie(COOKIE, access.new_session(), max_age=SESSION_DAYS * 86_400,
                            httponly=True, samesite="strict")
        return response

    @app.post("/salir")
    def logout():
        response = go("/entrar")
        response.delete_cookie(COOKIE)
        return response

    @app.get("/acceso", response_class=HTMLResponse)
    def access_page(request: Request):
        if access is None or not is_local(request):  # La clave solo se enseña en este equipo.
            return go("/")
        ip = lan_ip()
        return page(request, "acceso.html", tab="acceso", key=access.key,
                    ip_url=f"http://{ip}:{port}" if ip else "",
                    name_url=f"http://{socket.gethostname().lower()}:{port}")

    def do_update() -> tuple[str, list[str]]:
        result = realdata.update(paths.universe, paths.data, config())
        counts = result.quality["status"].value_counts().to_dict()
        summary = ", ".join(f"{n} {name}" for name, n in counts.items())
        details = [f"{r.ticker}: {r.notes}" for r in result.quality.itertuples()
                   if r.status != "ok" and isinstance(r.notes, str) and r.notes]
        return f"Datos actualizados: {summary}.", [*result.warnings, *details]

    # --- Cartera

    @app.get("/", response_class=HTMLResponse)
    def home(request: Request):
        today = date.today()
        entries = Ledger(paths.ledger).movements()
        movements = [m for _, m in entries]
        book = compute_book(movements)
        names = universe_names(paths)
        return page(request, "cartera.html", tab="cartera",
                    portfolio=position_rows(paths, book, names), book=book, year=today.year,
                    trades=quarter_trades(movements, today), quarter=(today.month - 1) // 3 + 1,
                    month_spent=-sum(m.cash for m in movements if m.type == "compra"
                                     and m.date[:7] == today.isoformat()[:7]),
                    min_spend=config().bank.min_spend_eur, updated=last_update(paths),
                    legacy=old_holdings(paths), has_movements=bool(entries))

    @app.post("/universo")
    def add_to_universe(ticker: str = Form(...)):
        ticker = ticker.strip().upper()
        if not TICKER.fullmatch(ticker):
            return go("/", ok="Ticker no válido")
        try:
            with writing():
                    realdata.add_to_universe(paths.universe, [ticker])
        except LedgerError as error:
            return go("/", ok=str(error))
        return go("/", ok=f"{ticker} añadido al universo. Actualiza los datos para valorarlo.")

    # --- Movimientos

    def movements_page(request: Request, form: dict[str, Any] | None = None, error: str = "",
                       duplicate: bool = False) -> HTMLResponse:
        ledger = Ledger(paths.ledger)
        entries = ledger.movements(include_voided=True)
        voided = ledger.voided()
        rows = [{"seq": e["seq"], "m": m, "voided": e["seq"] in voided,
                 "plan": e["month"] if e["kind"] == "execution" else "",
                 "override": e["data"].get("override", False)} for e, m in entries]
        rows.sort(key=lambda r: (r["m"].date, r["seq"]), reverse=True)
        months = sorted((e["month"] for e in ledger.events() if e["kind"] == "proposal"),
                        reverse=True)
        blank = {"type": "compra", "date": date.today().isoformat()}
        return page(request, "movimientos.html", 400 if error else 200, tab="movimientos",
                    rows=rows, kinds=KINDS, months=months, names=universe_names(paths),
                    form=blank | (form or {}), error=error, duplicate=duplicate,
                    today=date.today().isoformat())

    @app.get("/movimientos", response_class=HTMLResponse)
    def list_movements(request: Request):
        allowed = ("type", "date", "ticker", "shares", "price", "fee", "tax", "plan")
        prefill = {k: v for k, v in request.query_params.items() if k in allowed}
        return movements_page(request, prefill)

    @app.post("/movimientos")
    async def add_movement(request: Request):
        form = {k: str(v) for k, v in (await request.form()).items()}
        try:
            movement = build(form)
            with writing():
                ledger = Ledger(paths.ledger)
                ledger.verify()
                same = [m for _, m in ledger.movements()
                        if (m.date, m.type, m.ticker, m.shares, m.price, m.amount)
                        == (movement.date, movement.type, movement.ticker, movement.shares,
                            movement.price, movement.amount)]
                if same and form.get("repeat") != "1":
                    return movements_page(request, form, "Ya hay un movimiento igual. Si son dos "
                                          "operaciones distintas, márcalo y guarda otra vez.", True)
                plan = form.get("plan", "") if movement.type == "compra" else ""
                if plan:
                    ledger.add_plan_purchase(plan, movement)
                else:
                    ledger.add_movements([movement])
        except (MovementError, LedgerError) as error:
            return movements_page(request, form, str(error))
        return go("/movimientos", ok=f"{KINDS[movement.type]} guardada."
                  if movement.type in ("compra", "venta", "comision", "inicial", "alta")
                  else f"{KINDS[movement.type]} guardado.")

    @app.post("/movimientos/{seq}/anular")
    def void_movement(request: Request, seq: int):
        try:
            with writing():
                ledger = Ledger(paths.ledger)
                ledger.verify()
                ledger.void(seq)
        except (MovementError, LedgerError) as error:
            return movements_page(request, error=f"No se puede anular: {error}")
        return go("/movimientos", ok="Movimiento anulado. Sigue visible, pero ya no cuenta.")

    @app.post("/movimientos/{seq}/coste")
    def set_cost(request: Request, seq: int, price: str = Form("")):
        try:
            with writing():
                ledger = Ledger(paths.ledger)
                ledger.verify()
                ledger.set_cost(seq, parse_number(price, "Coste por acción"))
        except (MovementError, LedgerError) as error:
            return movements_page(request, error=str(error))
        return go("/movimientos", ok="Coste guardado.")

    @app.get("/movimientos.csv")
    def export_csv():
        text = to_csv(m for _, m in Ledger(paths.ledger).movements())
        return Response("\ufeff" + text, media_type="text/csv; charset=utf-8", headers={
            "Content-Disposition": f'attachment; filename="movimientos-{date.today()}.csv"'})

    @app.post("/movimientos/importar")
    async def import_csv(request: Request, archivo: UploadFile):
        content = await archivo.read(MAX_CSV_BYTES + 1)
        try:
            if len(content) > MAX_CSV_BYTES:
                raise MovementError("El CSV es demasiado grande")
            try:
                text = content.decode("utf-8")
            except UnicodeDecodeError:
                text = content.decode("cp1252", errors="replace")
            incoming = from_csv(text)
            with writing():
                ledger = Ledger(paths.ledger)
                ledger.verify()
                # Cada apunte ya registrado descarta una sola línea igual del fichero.
                pending = [(m.date, m.type, m.ticker, m.shares, m.price, m.amount)
                           for _, m in ledger.movements()]
                new = []
                for m in incoming:
                    key = (m.date, m.type, m.ticker, m.shares, m.price, m.amount)
                    if key in pending:
                        pending.remove(key)
                    else:
                        new.append(m)
                ledger.add_movements(new)
        except (MovementError, LedgerError) as error:
            return movements_page(request, error=f"No se ha importado nada. {error}")
        skipped = len(incoming) - len(new)
        extra = f" {skipped} ya estaban y se han omitido." if skipped else ""
        return go("/movimientos", ok=f"{len(new)} movimientos importados.{extra}")

    # --- Decisión del mes

    def decision_page(request: Request, error: str = "") -> HTMLResponse:
        ledger = Ledger(paths.ledger)
        month = date.today().isoformat()[:7]
        proposal = ledger.find("proposal", month)
        _, data_month = latest_prices(paths)
        voided = ledger.voided()
        bought = [e for e in ledger.events() if e["kind"] == "execution"
                  and e["month"] == month and e["seq"] not in voided]
        reports = sorted((p.stem for p in paths.reports.glob("*.html")
                          if re.fullmatch(r"\d{4}-\d\d", p.stem)), reverse=True)
        cfg = config()
        return page(request, "decision.html", 400 if error else 200, tab="decision",
                    month=month, journal=ledger.find("journal", month), proposal=proposal,
                    data_ready=data_month == month, updated=last_update(paths),
                    bought=bought, reports=reports, emotions=EMOTIONS,
                    names=universe_names(paths), bank=cfg.bank, error=error,
                    has_fred=bool(os.environ.get("FRED_API_KEY")))

    @app.get("/decision", response_class=HTMLResponse)
    def decision(request: Request):
        return decision_page(request)

    @app.post("/actualizar")
    def start_update():
        job.start("Actualizar datos", do_update)
        return go("/decision")

    @app.post("/diario")
    def add_journal(request: Request, ticker: str = Form(""), emotion: str = Form(...),
                    conviction: int = Form(...), note: str = Form("")):
        ticker = ticker.strip().upper()
        if not TICKER.fullmatch(ticker):
            return decision_page(request, "Indica el ticker que comprarías tú")
        try:
            with writing():
                ledger = Ledger(paths.ledger)
                ledger.verify()
                ledger.add_journal(date.today().isoformat()[:7], ticker, emotion, conviction,
                                   note.strip()[:1000])
        except LedgerError as error:
            return decision_page(request, str(error))
        return go("/decision", ok="Diario guardado.")

    @app.post("/proponer")
    def start_proposal(request: Request, cash: str = Form("0"), shadows: str = Form("")):
        month = date.today().isoformat()[:7]
        try:
            leftover = parse_number(cash, "Efectivo sobrante")
            if leftover < 0:
                raise MovementError("Efectivo sobrante: no puede ser negativo")
        except MovementError as error:
            return decision_page(request, str(error))

        def work() -> tuple[str, list[str]]:
            # Bloquea los apuntes mientras decide: la cartera no cambia a mitad de cálculo.
            with write_lock:
                result = propose_month(
                    config=paths.config if paths.config.exists() else None, datos=paths.data,
                    registro=paths.ledger, cartera=paths.holdings_csv,
                    fotos=paths.root / "registro" / "fotos", informes=paths.reports, mes=month,
                    efectivo=leftover, con_sombras=bool(shadows))
            return f"Propuesta de {month_name(month)} lista.", result.warnings

        job.start("Generar propuesta", work)
        return go("/decision")

    # --- Resultados

    @app.get("/resultados", response_class=HTMLResponse)
    def results(request: Request):
        updated = last_update(paths)
        try:
            cfg = config()
        except ValueError as error:  # Se edita a mano: mejor explicar el fallo que un error 500.
            return page(request, "resultados.html", 400, tab="resultados",
                        error=f"Revisa config.toml. {error}")
        benchmark = cfg.rules.benchmark_ticker
        close, tri = price_matrices(paths)
        ledger, asof = Ledger(paths.ledger), updated or date.today()
        movements = [m for _, m in ledger.movements()]

        def measure(moves: list[Any]) -> Any:
            return compute_performance(moves, close, tri, benchmark, asof, MIN_HISTORY_MONTHS)

        history = measure(movements)
        series = [result_line("Tu cartera", history, history)]
        if history.points:
            series.append({"name": benchmark, "values": [p.benchmark for p in history.points],
                           "years": {y["year"]: y["benchmark"] for y in history.years()}})
            series += [result_line(name, measure(group_movements(movements, rule)), history,
                                   group_unknown(movements, rule))
                       for name, rule in cfg.results.groups.items()]
        months = [{"label": f"{MONTHS[p.date.month - 1]} de {p.date.year}",
                   "year": p.date.year, "month": p.date.month, "value": p.value,
                   "closed": p.closed} for p in history.points]
        card = journal_scorecard(ledger, tri, benchmark, asof=asof)
        rows = card.to_dict("records")[::-1]
        return page(request, "resultados.html", tab="resultados", rows=rows,
                    summary=scorecard_summary(card), benchmark=benchmark, updated=updated,
                    unpriced=not tri.empty and benchmark not in tri, history=history,
                    months=months, series=series,
                    chart_series=[{"name": s["name"], "values": s["values"]} for s in series],
                    years=history.years(),
                    min_history=MIN_HISTORY_MONTHS,
                    done=sum(r["complete"] for r in rows), horizon=12, min_months=36)

    @app.get("/informes/{month}", response_class=HTMLResponse)
    def report(month: str):
        path = paths.reports / f"{month}.html"
        if not re.fullmatch(r"\d{4}-\d\d", month) or not path.exists():
            return HTMLResponse("No existe ese informe", 404)
        return FileResponse(path, media_type="text/html")

    @app.get("/api/tarea")
    def job_status():
        return job.snapshot()

    @app.get("/api/salud")
    def health():
        return {"app": "inversion-mensual", "version": __version__, "carpeta": str(paths.root)}

    if auto_update:
        stop = threading.Event()

        def loop() -> None:
            while True:
                last = last_update(paths)
                stale = last is None or (date.today() - last).days >= AUTO_UPDATE_DAYS
                this_month = date.today().isoformat()[:7]
                new_month = last is not None and last.isoformat()[:7] != this_month
                if paths.universe.exists() and (stale or new_month):
                    job.start("Actualizar datos", do_update)
                if stop.wait(6 * 3600):
                    return

        threading.Thread(target=loop, daemon=True, name="auto").start()
    return app


# --- Arranque -----------------------------------------------------------------------------

def running_at(url: str) -> dict[str, Any] | None:
    try:
        with urllib.request.urlopen(f"{url}/api/salud", timeout=2) as response:
            return json.load(response)
    except (OSError, ValueError):
        return None


def serve(root: Path, port: int = 8765, open_browser: bool = True,
          auto_update: bool = True, network: bool = False) -> None:
    import uvicorn

    root = root.resolve()
    load_env(root / ".env")
    url = f"http://127.0.0.1:{port}"
    if (running_at(url) or {}).get("app") == "inversion-mensual":
        if open_browser:
            webbrowser.open(url)
        return

    if sys.stdout is None:  # pythonw no tiene consola: todo va a un fichero.
        (root / "logs").mkdir(exist_ok=True)
        path = root / "logs" / "web.log"
        mode = "a" if path.exists() and path.stat().st_size < 5_000_000 else "w"
        sys.stdout = sys.stderr = path.open(mode, encoding="utf-8", buffering=1)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if open_browser:
        threading.Timer(1.5, webbrowser.open, args=(url,)).start()
    # proxy_headers=False: nadie puede hacerse pasar por este equipo con X-Forwarded-For.
    uvicorn.run(create_app(root, auto_update, network, port),
                host="0.0.0.0" if network else "127.0.0.1", port=port, access_log=False,
                log_config=None, proxy_headers=False)
