"""Seguimiento hacia delante: recoger hoy, puntuar hoy, medir meses despues.

fetch: escribe data/forward/pending.json con los titulares nuevos.
save:  valida data/forward/scored.json y lo anade a events.jsonl (nunca reescribe lo anterior).
"""
import difflib
import hashlib
import json
import random
import re
import sys
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import quote

import httpx

from senti import config
from senti.events import collect

DATA = config.ROOT / "data" / "forward"
WINDOW = timedelta(hours=36)
# avisos de bufetes, formularios y paginas automaticas: ocupan el hueco del dia sin ser noticia
SPAM = re.compile(r"(?i)law firm|class action|investor deadline|is investigating|\bForm (4|8-?K)\b|ETFs investing|"
                  r"earnings and revenue|put options|reports [\d.]+% interest")
FIELDS = {"about": (True, False), "direction": (-1, 0, 1), "importance": (0, 1, 2, 3), "surprise": (0, 1, 2)}


def history():
    path = DATA / "events.jsonl"
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def repeated(title, previous):
    return any(difflib.SequenceMatcher(None, title.lower(), p.lower()).ratio() > 0.6 for p in previous)


def pick(company, items, seen, now, rng):
    """Un titular por empresa y ejecucion, elegido al azar entre los candidatos nuevos."""
    name = collect.search_name(company["name"]).split()[0].lower()
    pool = [i for i in items
            if now - datetime.fromisoformat(i["published"]) <= WINDOW and name in i["title"].lower()
            and collect.STRONG.search(i["title"]) and not collect.NOISE.search(i["title"])
            and not SPAM.search(i["title"])
            and not repeated(i["title"], seen)]
    if not pool:
        return None
    item = rng.choice(pool)
    key = hashlib.sha1(f"{company['ticker']}|{item['title']}".encode()).hexdigest()[:10]
    return {"id": key, "ticker": company["ticker"], "company": company["name"], "sector": company["sector"], **item}


def search(client, company):
    spanish = company["ticker"].endswith(".MC")
    edition = "hl=es&gl=ES&ceid=ES:es" if spanish else "hl=en-US&gl=US&ceid=US:en"
    q = f'"{collect.search_name(company["name"])}" when:2d'
    r = client.get(f"https://news.google.com/rss/search?q={quote(q)}&{edition}")
    r.raise_for_status()
    items = []
    for e in ET.fromstring(r.content).iter("item"):
        source = e.findtext("source") or ""
        published = parsedate_to_datetime(e.findtext("pubDate")).astimezone(timezone.utc)
        items.append({"title": e.findtext("title", "").removesuffix(f" - {source}"), "source": source,
                      "published": published.isoformat()})
    return items


def fetch():
    now = datetime.now(timezone.utc)
    seen = {}
    for event in history():
        if now - datetime.fromisoformat(event["first_seen"]) <= timedelta(days=7):
            seen.setdefault(event["ticker"], []).append(event["title"])
    out, failed, rng = [], [], random.Random(now.strftime("%Y-%m-%d"))
    with httpx.Client(headers={"User-Agent": "Mozilla/5.0"}, timeout=30, follow_redirects=True) as client:
        for company in collect.universe():
            try:
                event = pick(company, search(client, company), seen.get(company["ticker"], []), now, rng)
                if event:
                    out.append(event | {"first_seen": now.isoformat()})
            except (httpx.HTTPError, ET.ParseError):
                failed.append(company["ticker"])
                if len(failed) > 20:
                    break
            time.sleep(0.6)
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / "scored.json").unlink(missing_ok=True)
    visible = [{k: e[k] for k in ("id", "company", "sector", "title")} | {"date": e["published"][:10]} for e in out]
    (DATA / "full.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    (DATA / "pending.json").write_text(json.dumps(visible, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"pendientes {len(out)}; empresas con fallo {len(failed)}")
    return 1 if len(failed) > 20 else 0


def merge(events, scores, known, scorer, now):
    """Une titulares y puntuaciones. Falla si falta alguna o hay un valor fuera de rango."""
    by_id = {s["id"]: s for s in scores}
    out = []
    for event in events:
        if event["id"] in known:
            continue
        score = by_id.get(event["id"])
        if score is None:
            raise ValueError(f"falta la puntuacion de {event['id']}")
        for field, allowed in FIELDS.items():
            if score.get(field) not in allowed:
                raise ValueError(f"{event['id']}: {field}={score.get(field)!r}")
        out.append(event | {k: score[k] for k in FIELDS} | {"type": score.get("type", "otro"),
                                                            "scorer": scorer, "scored_at": now})
    return out


def save(scorer):
    events = json.loads((DATA / "full.json").read_text(encoding="utf-8"))
    scores = json.loads((DATA / "scored.json").read_text(encoding="utf-8"))
    new = merge(events, scores, {e["id"] for e in history()}, scorer, datetime.now(timezone.utc).isoformat())
    with open(DATA / "events.jsonl", "a", encoding="utf-8") as f:
        f.writelines(json.dumps(e, ensure_ascii=False) + "\n" for e in new)
    print(f"guardadas {len(new)}; total {len(history())}")
    return 0


def report():
    from senti.events import study

    events = history()
    collect.END = datetime.now(timezone.utc).date() - timedelta(days=1)  # solo cierres completos
    real = study.build(events)
    if len(real) < 30 or (real["importance"] >= 2).sum() < 10:
        print(f"pocos casos medibles: {len(real)} de {len(events)}")
        return 0
    out = {"real": study.summarize(real), "placebo": study.summarize(study.build(events, shift=20))}
    (DATA / "results.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    real.to_csv(DATA / "events.csv", sep=";", index=False, encoding="utf-8-sig")
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    command = sys.argv[1]
    if command == "save":
        sys.exit(save(sys.argv[2]))
    sys.exit({"fetch": fetch, "report": report}[command]())
