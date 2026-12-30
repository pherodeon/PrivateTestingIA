"""Agrupa noticias en acontecimientos y redacta la cronologia en Markdown."""
import re
from collections import Counter

import numpy as np

CATEGORIES = {
    "Resultados": r"result|benefici|ganancia|ingresos|earnings|profit|revenue|ebitda",
    "Operaciones corporativas": r"adquir|compra|venta|vende|fusi[oó]n|\bopa\b|acquir|merger|stake|deal",
    "Regulacion y justicia": r"cnmc|bruselas|tribunal|sentencia|multa|juez|regula|court|fine[ds]?\b|lawsuit",
    "Dividendo y bolsa": r"dividend|acci[oó]n|acciones|bolsa|recompra|shares|stock|buyback|rating",
    "Inversion y proyectos": r"inver|proyecto|planta|parque|contrato|acuerdo|invest|project|contract|agreement",
    "Directivos y empleo": r"consejero|presidente|\bceo\b|nombra|dimit|despid|\bere\b|huelga|layoff|appoint",
    "Incidencias": r"apag[oó]n|incendio|accidente|ciberataque|aver[ií]a|outage|blackout|breach",
}


NOISE = (r"\bbetter (stock|buy|energy)|\bvs\.? .*\b(buy|stock|bets?)\b|\bshould you\b|"
         r"\bis .* stock\b|stock (forecasts?|opinions)|price target|maintains .*rating|"
         r"\bzacks\b|seasonal returns|\bwhat (moved|could|just)\b|here'?s why|"
         r"why is .* stock|stocks? to (watch|buy)|biggest moves|(out|under)performs")


def is_noise(title):
    """Opinion o cotizacion, no un acontecimiento."""
    return bool(re.search(NOISE, title, re.I))


def category(title):
    for name, rx in CATEGORIES.items():
        if re.search(rx, title, re.I):
            return name
    return "Otros"


def cluster(items, vectors, threshold=0.70, days=4):
    """Une titulares parecidos y cercanos en el tiempo. Se compara con el primero del grupo."""
    events = []
    unit = [v / (np.linalg.norm(v) or 1) for v in vectors]
    for i in sorted(range(len(items)), key=lambda k: items[k]["date"]):
        best, best_sim = None, threshold
        for ev in events:
            if (items[i]["date"] - ev["last"]).days > days:
                continue
            sim = float(unit[i] @ ev["seed"])
            if sim >= best_sim:
                best, best_sim = ev, sim
        if best is None:
            events.append({"seed": unit[i], "items": [items[i]], "last": items[i]["date"]})
        else:
            best["items"].append(items[i])
            best["last"] = items[i]["date"]
    return events


def weight(event):
    """Importancia: medios distintos, despues numero de piezas y presencia en titular."""
    its = event["items"]
    return (len({i["source"] for i in its}), len(its), max(i["score"] for i in its))


def excerpt(event, rx):
    for it in event["items"]:
        for sentence in re.split(r"(?<=[.!?])\s+", it["text"]):
            if re.search(rx, sentence) and 40 < len(sentence) < 400:
                return " ".join(sentence.split())
    return ""


def report(company, start, end, items, events, rx, per_month=6, notes=()):
    lines = [f"# {company}: acontecimientos del {start} al {end}", "",
             f"{len(items)} noticias, {len(events)} acontecimientos. Se muestran los {per_month} "
             "con mas cobertura de cada mes.", ""]
    months = sorted({f"{ev['items'][0]['date']:%Y-%m}" for ev in events})
    volume = Counter(f"{i['date']:%Y-%m}" for i in items)
    cats = Counter(category(ev["items"][0]["title"]) for ev in events)
    lines += ["**Temas:** " + ", ".join(f"{c} ({n})" for c, n in cats.most_common()), ""]
    for month in months:
        group = [e for e in events if f"{e['items'][0]['date']:%Y-%m}" == month]
        top = sorted(sorted(group, key=weight, reverse=True)[:per_month],
                     key=lambda e: e["items"][0]["date"])
        lines += [f"## {month} ({volume[month]} noticias)", ""]
        for ev in top:
            first = ev["items"][0]
            sources = {i["source"]: i["url"] for i in ev["items"]}
            links = ", ".join(f"[{s or 'enlace'}]({u})" for s, u in list(sources.items())[:4])
            more = f" y {len(sources) - 4} mas" if len(sources) > 4 else ""
            lines.append(f"- **{first['date']}** · {category(first['title'])} · {first['title']}")
            text = excerpt(ev, rx)
            if text:
                lines.append(f"  > {text}")
            lines.append(f"  Fuentes: {links}{more}")
        lines.append("")
    lines += ["## Cobertura y limites", "",
              "- Cronologia automatica por titulares: no verifica hechos ni mide impacto real.",
              "- Google News devuelve como mucho 100 resultados por mes e idioma.", *notes]
    return "\n".join(lines) + "\n"
