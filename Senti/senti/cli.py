import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import typer

from senti import clock, config
from senti import ingest as ingest_mod
from senti import labels as labels_mod
from senti.features import sets
from senti.report import html
from senti.scoring import encoder, llm, queue
from senti.sources import equity as equity_source
from senti.sources import news
from senti.sources import power as power_source
from senti.store import db
from senti.study import runner

app = typer.Typer(help="Sentimiento de noticias y mercado. No genera ordenes de compra.",
                  no_args_is_help=True, pretty_exceptions_show_locals=False)


def conn():
    return db.connect(config.db_path())


def make_scorer(name):
    cfg = config.load("scoring")
    if name == "encoder":
        e = cfg["encoder"]
        return encoder.EncoderScorer(config.ROOT / e["dir"], e["repo"], e["revision"], e["max_tokens"])
    if name == "llm":
        return llm.LLMScorer(cfg["llm"]["url"], cfg["llm"]["model"], cfg["llm"]["timeout"])
    raise typer.BadParameter("scorer: encoder o llm")


@app.command()
def ingest(skip_news: bool = False, skip_market: bool = False):
    """Noticias (solo lectura sobre DailyPlanet) y datos de mercado."""
    cfg, targets, c = config.load("study"), config.targets(), conn()
    start = date.fromisoformat(cfg["data"]["start"])
    if not skip_news:
        source = news.DailyPlanetSource(cfg["data"]["sources"])
        n = ingest_mod.ingest_news(c, source, targets, datetime.combine(start, datetime.min.time(), clock.MADRID),
                                   cfg["data"]["duplicate_cosine"], cfg["data"]["duplicate_days"])
        print(f"noticias leidas: {n}")
    if skip_market:
        return
    history = start - timedelta(days=260)  # ventana de estimacion anterior a la primera noticia
    failures = []
    for key, ticker in [(cfg["equity"]["index"], cfg["equity"]["index"])] + [
            (t.id, t.ticker) for t in targets if t.kind == "equity"]:
        try:
            db.put_market(c, key, equity_source.fetch(ticker, history))
        except Exception as exc:
            failures.append(f"{ticker}: {exc}")
    try:
        stored = db.get_market(c, "ES_POWER")
        have = set(stored.index[stored["price"].notna()]) if len(stored) else set()
        today = date.today()
        days = [d.date() for d in pd.date_range(start - timedelta(days=30), today)]
        price = pd.concat([stored["price"] if len(stored) else pd.Series(dtype=float),
                           power_source.prices([d for d in days if str(d) not in have])])
        parts = [price.rename("price"), power_source.gas(range(days[0].year, today.year + 1)),
                 power_source.co2(days[0]), power_source.ree(days[0], today)]
        db.put_market(c, "ES_POWER", pd.concat(parts, axis=1).sort_index())
    except Exception as exc:
        failures.append(f"electricidad: {type(exc).__name__}: {exc}")
    print("mercado actualizado" if not failures else "FALLOS de mercado: " + "; ".join(failures))
    if failures:
        raise typer.Exit(1)


@app.command()
def audit():
    """Fase 0: volumen, idiomas, calidad de fechas y enlaces."""
    c = conn()
    total, usable = c.execute("SELECT count(*), count(available_at) FROM doc").fetchone()
    if not total:
        sys.exit("sin noticias: ejecuta `senti ingest`")
    print(f"documentos {total}; con hora utilizable {usable / total:.1%} (criterio: >= 80 %)")
    for title, sql in [("calidad", "quality"), ("idioma", "lang"), ("medio", "source")]:
        print(title, dict(c.execute(f"SELECT {sql}, count(*) FROM doc GROUP BY 1 ORDER BY 2 DESC")))
    print("por mes", dict(c.execute("SELECT substr(available_at,1,7), count(*) FROM doc GROUP BY 1 ORDER BY 1")))
    print("enlaces", dict(c.execute("SELECT target_id, count(*) FROM doc_target GROUP BY 1 ORDER BY 2 DESC")))
    print("repetidas", c.execute("SELECT count(*) FROM doc WHERE group_id != doc_id").fetchone()[0])


@app.command()
def score(scorer: str = "encoder", limit: int = None):
    """Vacia la cola pendiente."""
    s = make_scorer(scorer)
    batch = config.load("scoring")["encoder"]["batch"] if scorer == "encoder" else 4

    def progress(done, total):
        if done % (batch * 50) == 0 or done == total:
            print(f"{done}/{total}", flush=True)

    n, failed = queue.run(conn(), s, config.targets(), batch, limit, progress)
    print(f"puntuadas {n}, fallidas {failed}")
    if n and failed / n > config.load("scoring")["health"]["max_failed"]:
        print("AVISO: demasiados fallos")
        raise typer.Exit(1)


@app.command()
def bench(scorer: str = "encoder", n: int = 200):
    """Velocidad real en este equipo (no guarda resultados)."""
    s, c = make_scorer(scorer), conn()
    items = []
    for row in c.execute("SELECT dt.doc_id, dt.target_id, d.title, d.body FROM doc_target dt JOIN doc d "
                         "USING (doc_id) WHERE d.lang='es' ORDER BY dt.doc_id LIMIT ?", (n,)):
        task = "power" if row[1] == "ES_POWER" else "company"
        items.append(queue.ScoreRequest(doc_id=row[0], target_id=row[1], target_name=row[1], task="company"
                     if scorer == "encoder" else task, text=f"{row[2]}. {(row[3] or '')[:1200]}"))
    if not items:
        sys.exit("nada que medir")
    seconds = sum(r.seconds for i in range(0, len(items), 16) for r in s.score(items[i:i + 16])) / len(items)
    print(f"{seconds:.3f} s/noticia; 200 al dia: {200 * seconds / 60:.1f} min; "
          f"100.000: {1e5 * seconds / 3600:.1f} h")


@app.command()
def features(sets_: str = typer.Option("N,M,L", "--set"), scorer_id: str = None):
    """Materializa las variables diarias hasta dev_end (el tramo reservado no se toca)."""
    cfg, c = config.load("study"), conn()
    days = pd.date_range(runner.news_start(c), cfg["data"]["dev_end"]).strftime("%Y-%m-%d")
    scorer_id = scorer_id or runner.scorers_for(c, "company")[0]
    for target in config.targets():
        sid = scorer_id if target.kind == "equity" else runner.scorers_for(c, "power")[0]
        for name in sets_.split(","):
            f = sets.Features(c, name, sid)
            with c:
                c.executemany("INSERT OR REPLACE INTO feature_day VALUES (?,?,?,?)", [
                    (target.id, d, name, json.dumps(f.build(target, clock.cutoff(target.kind,
                     date.fromisoformat(d))))) for d in days])
        print(target.id, len(days))


@app.command()
def study(open_holdout: bool = typer.Option(False, help="Abre el tramo reservado. Solo una vez.")):
    """Contrastes N, M, L. Se lanza siempre a mano."""
    c = conn()
    run_id, results = runner.run(c, open_holdout)
    out = config.ROOT / "reports" / run_id
    path = html.render(c, run_id, out / "informe.html")
    for table in ("feature_day", "market_day"):
        pd.read_sql_query(f"SELECT * FROM {table}", c).query("date <= @e", local_dict={
            "e": "9999" if open_holdout else config.load("study")["data"]["dev_end"]}
        ).to_parquet(out / f"{table}.parquet")
    (out / "results.json").write_text(json.dumps(results, indent=1), encoding="utf-8")
    print(run_id, path)


@app.command()
def report(run: str = typer.Option(..., "--run")):
    print(html.render(conn(), run, config.ROOT / "reports" / run / "informe.html"))


@app.command()
def labels(out: Path = Path("labels/etiquetas.csv"), repeat: bool = False):
    """Genera la hoja para etiquetar (400), o 50 para reetiquetar con --repeat."""
    path = config.ROOT / out
    if repeat:
        frame = pd.read_csv(path, sep=";", encoding="utf-8-sig").sample(50, random_state=11)
        frame["label"], path = "", path.with_name("reetiquetar.csv")
    else:
        frame = labels_mod.sample(conn(), config.targets())
    if path.exists():
        sys.exit(f"{path} ya existe: no se sobrescriben etiquetas")
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, sep=";", index=False, encoding="utf-8-sig")
    print(path, len(frame))


@app.command()
def evaluate(scorer: str = "encoder", path: Path = Path("labels/etiquetas.csv")):
    """F1 macro frente a las etiquetas propias."""
    print(json.dumps(labels_mod.evaluate(conn(), make_scorer(scorer), config.ROOT / path), indent=1))


@app.command()
def export_encoder():
    """Descarga el codificador y lo convierte a ONNX int8 (uv sync --extra export)."""
    e = config.load("scoring")["encoder"]
    encoder.export(e["repo"], e["revision"], config.ROOT / e["dir"])
    print("modelo listo en", e["dir"])


@app.command()
def health():
    """Sale con error si faltan noticias o fallan demasiadas puntuaciones."""
    h, c = config.load("scoring")["health"], conn()
    problems = []
    last = c.execute("SELECT max(first_seen_at) FROM doc").fetchone()[0]
    limit = datetime.now(timezone.utc) - timedelta(hours=h["max_hours_without_news"])
    if not last or datetime.fromisoformat(last) < limit:
        problems.append(f"sin noticias nuevas desde {last}")
    failed, total = c.execute("SELECT coalesce(sum(status='failed'),0), count(*) FROM score").fetchone()
    if total and failed / total > h["max_failed"]:
        problems.append(f"fallan {failed / total:.1%} de las puntuaciones")
    print("; ".join(problems) or "ok")
    raise typer.Exit(1 if problems else 0)


@app.command()
def backup(destination: Path = None):
    """Copia de la SQLite con la API de backup, comprobada."""
    path = destination or config.db_path().parent / "backup" / f"senti-{date.today():%a}.db"
    db.backup(config.db_path(), path)
    print(path)


if __name__ == "__main__":
    app()
