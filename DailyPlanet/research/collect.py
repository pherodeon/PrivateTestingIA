"""Localiza noticias de una empresa en la base de datos y en Google News."""
import csv
import json
import re
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import quote

import feedparser

import config
import db
import download

COMPANIES = Path(__file__).with_name("companies.csv")
CACHE = config.BASE_DIR / "data" / "research_cache"
EDITIONS = {"es": "hl=es&gl=ES&ceid=ES:es", "en": "hl=en-US&gl=US&ceid=US:en"}


def aliases_for(company, extra=()):
    with open(COMPANIES, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f, delimiter=";"):
            if row["name"].lower() == company.lower():
                return [*row["aliases"].split("|"), *extra]
    return [company, *extra]


def exclusion_for(company):
    """Expresion de titulares o fuentes a descartar (p. ej. patrocinios deportivos)."""
    with open(COMPANIES, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f, delimiter=";"):
            if row["name"].lower() == company.lower():
                return row.get("exclude") or ""
    return ""


def pattern(aliases):
    """Palabra completa y sensible a mayusculas: 'Meta' no es 'meta'."""
    return r"(?<!\w)(?:" + "|".join(map(re.escape, aliases)) + r")(?!\w)"


def relevance(title, text, rx):
    """2 = en el titular, 1 = dos o mas menciones en el texto, 0 = de pasada."""
    if re.search(rx, title or ""):
        return 2
    return 1 if len(re.findall(rx, text or "")) >= 2 else 0


def from_db(aliases, start, end):
    rx = pattern(aliases)
    # prefiltro en SQL (subcadena); la palabra completa se comprueba en Python
    likes = [f"%{a}%" for a in aliases]
    with db.connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT title, raw_text, source_url, source, published_at FROM articles "
                    "WHERE published_at >= %s AND published_at < %s "
                    "AND (title LIKE ANY(%s) OR raw_text LIKE ANY(%s))",
                    (start, end + timedelta(days=1), likes, likes))
        rows = cur.fetchall()
    out = []
    for title, text, url, source, published in rows:
        score = relevance(title, text, rx)
        if score:
            host = re.sub(r"^https?://(www\.)?", "", source or url).split("/")[0]
            out.append({"title": title or "", "text": text or "", "url": url, "source": host,
                        "date": published.astimezone(timezone.utc).date(), "score": score})
    return out


def month_windows(start, end):
    while start <= end:
        nxt = date(start.year + start.month // 12, start.month % 12 + 1, 1)
        yield start, min(nxt - timedelta(days=1), end)
        start = nxt


def google_month(query, start, end, edition):
    """Titulares de un tramo (Google devuelve como mucho 100). Se cachea si ya esta cerrado."""
    path = CACHE / f"{re.sub(r'[^A-Za-z0-9]+', '_', query)}_{edition}_{start}_{end}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    q = f"{query} after:{start - timedelta(days=1)} before:{end + timedelta(days=1)}"
    feed = feedparser.parse(download.get(
        f"https://news.google.com/rss/search?q={quote(q)}&{EDITIONS[edition]}").content)
    items = []
    for e in feed.entries:
        source = (e.get("source") or {}).get("title", "")
        title = e.title.removesuffix(f" - {source}")
        day = parsedate_to_datetime(e.published).astimezone(timezone.utc).date()
        items.append({"title": title, "url": e.link, "source": source, "date": str(day)})
    if end < datetime.now(timezone.utc).date() - timedelta(days=2):
        CACHE.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")
    return items


def from_google(aliases, start, end, editions=("es", "en")):
    rx = pattern(aliases)
    query = " OR ".join(f'"{a}"' for a in aliases)
    out, errors = [], []
    for first, last in month_windows(start, end):
        for edition in editions:
            try:
                items = google_month(query, first, last, edition)
            except Exception as exc:
                errors.append(f"{first:%Y-%m} {edition}: {type(exc).__name__}")
                continue
            for it in items:
                day = date.fromisoformat(it["date"])
                if start <= day <= end and re.search(rx, it["title"]):
                    out.append({**it, "date": day, "text": "", "score": 2})
    return out, errors
