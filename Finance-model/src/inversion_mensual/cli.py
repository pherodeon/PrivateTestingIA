"""Interfaz de línea de comandos del ciclo mensual."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from . import llm
from .backtest import evaluate, run_shadows
from .config import load_config
from .data import load_bundle, validate
from .decision import Portfolio, decide
from .ledger import EMOTIONS, Ledger, snapshot_bundle
from .model import ic_table, model_gate
from .pipeline import prepare
from .report import render_report
from .synthetic import make_synthetic


def _latest_month(bundle) -> pd.Timestamp:
    return bundle.month_ends()[-1]


def _month_key(t: pd.Timestamp) -> str:
    return t.strftime("%Y-%m")


def _run_month(bundle, cfg, t, holdings, cash):
    """Prepara los datos hasta ``t`` y produce la decisión de la estrategia completa."""
    prepared = prepare(bundle, cfg, t)
    ctx = prepared.contexts[t]
    missing = sorted(k for k in holdings if k not in ctx.close.index or pd.isna(ctx.close[k]))
    if missing:
        raise SystemExit(f"Posiciones sin precio en {t.date()}: {missing}")
    portfolio = Portfolio.from_shares(holdings, ctx.close, ctx.tri, cash)
    gate = model_gate(ic_table(prepared.panel, prepared.oos), t, cfg.model)
    current = prepared.oos.loc[prepared.oos["date"] == t]
    predictions = current.set_index("ticker")["model_pred"] if not current.empty else None
    return prepared, decide(ctx, "completo", portfolio, cfg, predictions, gate)


def _load_holdings(path: Path, ledger: Ledger) -> dict[str, float]:
    """Cartera inicial en CSV (``ticker,shares``) más lo ejecutado en el registro."""
    holdings: dict[str, float] = {}
    if path.exists():
        frame = pd.read_csv(path)
        holdings = dict(zip(frame["ticker"], frame["shares"].astype(float)))
    for ticker, shares in ledger.holdings().items():
        holdings[ticker] = holdings.get(ticker, 0.0) + shares
    return holdings


def cmd_demo(args: argparse.Namespace) -> None:
    cfg = load_config(args.config)
    bundle = make_synthetic(seed=args.semilla, signal=args.senal)
    for warning in validate(bundle):
        print("Aviso:", warning)
    t = _latest_month(bundle)
    prepared, decision = _run_month(bundle, cfg, t, {}, 0.0)
    shadows = run_shadows(prepared, cfg)
    banner = (f"DEMOSTRACIÓN CON DATOS SINTÉTICOS (señal={args.senal}, semilla={args.semilla}). "
              "No dice nada del mercado real.")
    path = render_report(decision, cfg, args.salida, shadows, banner=banner)
    table = evaluate(shadows)
    print(table[["months", "xirr", "excess_annual", "tstat", "verdict"]].round(3).to_string())
    print(f"\nInforme: {path}")


def cmd_actualizar(args: argparse.Namespace) -> None:
    from . import realdata

    cfg = load_config(args.config)
    result = realdata.update(args.universo, args.datos, cfg)
    columns = ["ticker", "status", "currency", "price_months", "annual_reports",
               "last_period_end", "missing", "notes"]
    table = result.quality.reindex(columns=columns)
    with pd.option_context("display.max_colwidth", 60, "display.width", 200):
        print(table.to_string(index=False))
    for warning in result.warnings:
        print("Aviso:", warning)
    counts = result.quality["status"].value_counts().to_dict()
    print(f"\nDatos en {result.directory}: {counts}. Detalle en calidad.csv.")


def cmd_diario(args: argparse.Namespace) -> None:
    ledger = Ledger(args.registro)
    ledger.add_journal(args.mes, args.ticker, args.emocion, args.conviccion, args.nota)
    print(f"Diario de {args.mes} registrado.")


def cmd_proponer(args: argparse.Namespace) -> None:
    cfg = load_config(args.config)
    bundle = load_bundle(args.datos)
    for warning in validate(bundle):
        print("Aviso:", warning)
    t = pd.Timestamp(args.mes) + pd.offsets.MonthEnd(0) if args.mes else _latest_month(bundle)
    month = _month_key(t)
    ledger = Ledger(args.registro)
    ledger.verify()
    if not ledger.find("journal", month) and not args.sin_diario:
        raise SystemExit(f"Falta el diario de {month}. Ejecuta primero el comando 'diario'.")
    if ledger.find("proposal", month):
        raise SystemExit(f"Ya existe propuesta para {month}.")

    holdings = _load_holdings(Path(args.cartera), ledger)
    prepared, decision = _run_month(bundle, cfg, t, holdings, args.efectivo)
    snapshot = snapshot_bundle(bundle.asof(t), args.fotos, month)
    ledger.add_proposal(month, decision, snapshot, forced_without_journal=args.sin_diario)
    text = llm.devils_advocate(decision, llm.get_backend(cfg.llm))
    shadows = run_shadows(prepared, cfg) if args.con_sombras else None
    path = render_report(decision, cfg, Path(args.informes) / f"{month}.html", shadows, text)
    for order in decision.orders:
        print(f"Comprar {order.shares} × {order.ticker} ({order.total:.2f} €): {order.reason}")
    print(f"Informe: {path}")


def cmd_ejecutar(args: argparse.Namespace) -> None:
    ledger = Ledger(args.registro)
    ledger.verify()
    event = ledger.add_execution(args.mes, args.ticker, args.acciones, args.precio,
                                 args.comision, args.impuesto)
    suffix = " Te has apartado de la propuesta." if event["data"]["override"] else ""
    print(f"Ejecución registrada.{suffix}")


def cmd_verificar(args: argparse.Namespace) -> None:
    ledger = Ledger(args.registro)
    ledger.verify()
    print(json.dumps({"eventos": len(ledger.events()), "estado": "íntegro"}, ensure_ascii=False))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="inversion-mensual", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    def add_common(p: argparse.ArgumentParser) -> None:
        p.add_argument("--registro", default="registro/ledger.jsonl")

    demo = sub.add_parser("demo", help="Ejecuta todo con datos sintéticos")
    demo.add_argument("--config")
    demo.add_argument("--senal", type=float, default=1.0)
    demo.add_argument("--semilla", type=int, default=7)
    demo.add_argument("--salida", default="informes/demo.html")
    demo.set_defaults(func=cmd_demo)

    refresh = sub.add_parser("actualizar", help="Descarga datos reales de Yahoo Finance y FRED")
    refresh.add_argument("--config")
    refresh.add_argument("--universo", default="universo.csv")
    refresh.add_argument("--datos", default="datos")
    refresh.set_defaults(func=cmd_actualizar)

    journal = sub.add_parser("diario", help="Registra tu intuición antes de la propuesta")
    add_common(journal)
    journal.add_argument("--mes", required=True, help="AAAA-MM")
    journal.add_argument("--ticker", required=True)
    journal.add_argument("--emocion", required=True, choices=EMOTIONS)
    journal.add_argument("--conviccion", type=int, required=True, choices=range(1, 6))
    journal.add_argument("--nota", default="")
    journal.set_defaults(func=cmd_diario)

    propose = sub.add_parser("proponer", help="Genera la propuesta del mes")
    add_common(propose)
    propose.add_argument("--config")
    propose.add_argument("--datos", required=True)
    propose.add_argument("--mes", help="AAAA-MM; por defecto, el último con precios")
    propose.add_argument("--cartera", default="cartera.csv")
    propose.add_argument("--efectivo", type=float, default=0.0)
    propose.add_argument("--fotos", default="registro/fotos")
    propose.add_argument("--informes", default="informes")
    propose.add_argument("--con-sombras", action="store_true")
    propose.add_argument("--sin-diario", action="store_true",
                         help="Omite el diario y lo deja anotado en el registro")
    propose.set_defaults(func=cmd_proponer)

    execute = sub.add_parser("ejecutar", help="Registra la compra realizada")
    add_common(execute)
    execute.add_argument("--mes", required=True)
    execute.add_argument("--ticker", required=True)
    execute.add_argument("--acciones", type=float, required=True)
    execute.add_argument("--precio", type=float, required=True)
    execute.add_argument("--comision", type=float, default=0.0)
    execute.add_argument("--impuesto", type=float, default=0.0)
    execute.set_defaults(func=cmd_ejecutar)

    verify = sub.add_parser("verificar", help="Comprueba la integridad del registro")
    add_common(verify)
    verify.set_defaults(func=cmd_verificar)
    return parser


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
