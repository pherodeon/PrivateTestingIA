"""Uso: python -m research Endesa --desde 2025-01-01 [--hasta ...] [--sin-web]"""
import argparse
import re
import sys
from datetime import date, datetime

import config
import embeddings
from research import collect, timeline


def main():
    p = argparse.ArgumentParser(prog="python -m research", description=__doc__)
    p.add_argument("empresa")
    p.add_argument("--desde", type=date.fromisoformat, default=date(2025, 1, 1))
    p.add_argument("--hasta", type=date.fromisoformat, default=date.today())
    p.add_argument("--alias", action="append", default=[], help="nombre alternativo (repetible)")
    p.add_argument("--por-mes", type=int, default=6)
    p.add_argument("--sin-web", action="store_true", help="solo la base de datos local")
    p.add_argument("--sin-bbdd", action="store_true", help="solo Google News")
    p.add_argument("--con-bolsa", action="store_true", help="no filtrar opinion y cotizacion")
    a = p.parse_args()
    if a.desde > a.hasta:
        p.error("--desde es posterior a --hasta")

    aliases = collect.aliases_for(a.empresa, a.alias)
    items, notes = [], [f"- Alias buscados: {', '.join(aliases)}."]
    if not a.sin_bbdd:
        found = collect.from_db(aliases, a.desde, a.hasta)
        items += found
        notes.append(f"- Base de datos local: {len(found)} noticias.")
    if not a.sin_web:
        found, errors = collect.from_google(aliases, a.desde, a.hasta)
        items += found
        notes.append(f"- Google News: {len(found)} titulares.")
        if errors:
            notes.append(f"- Tramos fallidos: {'; '.join(errors)}.")
    exclude = collect.exclusion_for(a.empresa)
    if exclude:
        before = len(items)
        items = [i for i in items if not re.search(exclude, f"{i['title']} | {i['source']}")]
        notes.append(f"- Descartados por la columna exclude de companies.csv: {before - len(items)}.")
    if not a.con_bolsa:
        before = len(items)
        items = [i for i in items if not timeline.is_noise(i["title"])]
        notes.append(f"- Descartados por opinion o cotizacion: {before - len(items)}.")
    seen, unique = set(), []
    for it in items:  # primero la BBDD: conserva el texto
        key = (it["title"].lower().strip(), it["source"].lower())
        if key not in seen:
            seen.add(key)
            unique.append(it)
    if not unique:
        sys.exit("Sin noticias para esa empresa y fechas.")

    events = timeline.cluster(unique, embeddings.embed([i["title"] for i in unique]))
    events = timeline.merge(events, aliases)
    text = timeline.report(a.empresa, a.desde, a.hasta, unique, events,
                           collect.pattern(aliases), a.por_mes, notes)
    out = config.BASE_DIR / "research" / "reports"
    out.mkdir(exist_ok=True)
    slug = re.sub(r"\W+", "_", a.empresa).strip("_")
    path = out / f"{slug}_{a.desde}_{a.hasta}_{datetime.now():%H%M}.md"
    path.write_text(text, encoding="utf-8")
    print(f"{len(unique)} noticias, {len(events)} acontecimientos\n{path}")


if __name__ == "__main__":
    main()
