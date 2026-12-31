"""Titulares por empresa (Google News, por trimestres) y seleccion de candidatos SIN mirar precios."""
import csv
import hashlib
import json
import random
import re
import time
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import quote

import httpx

from senti import config

DATA = config.ROOT / "data" / "events"
START, END = date(2025, 1, 1), date(2026, 6, 30)  # solo desarrollo
QUERY = {"Vale": "Vale mining", "Visa": "Visa Inc", "Mosaic": "Mosaic fertilizer", "Eni": "Eni energy",
         "Nu Holdings": "Nubank", "Alphabet": "Google", "Meta Platforms": "Meta Zuckerberg",
         "Archer-Daniels-Midland": "Archer-Daniels-Midland", "RTX": "RTX Raytheon", "ML": "Michelin"}
STRONG = re.compile(r"(?i)\b(CEO|chief executive|resign|steps? down|appoint|approv|FDA|trial|breakthrough|"
                    r"acqui|merger|takeover|buyback|dividend|guidance|forecast|profit|earnings|results|"
                    r"fine[sd]?|lawsuit|probe|antitrust|ban|tariff|contract|order|deal|partnership|invest|"
                    r"layoff|cuts?\b|recall|hack|cyber|outage|blackout|"
                    r"consejero delegado|presidente|dimit|relev|nombra|aprueba|adquiere|compra|OPA|fusi[oó]n|"
                    r"beneficio|resultados|dividendo|multa|demanda|sanci|contrato|acuerdo|invierte|despid)")
NOISE = re.compile(r"(?i)(shares?|stock)\b|price target|analyst|rating|should you|buy now|valuation|"
                   r"holdings in|stake in .* by|short interest|cotiza|en bolsa|acciones de|Ibex|precio objetivo")


def universe():
    path = config.ROOT.parent / "Finance-model" / "universo.csv"
    with open(path, encoding="utf-8-sig") as f:
        rows = csv.DictReader(line for line in f if not line.startswith("#"))
        return [r for r in rows if r["asset_type"] == "stock"]


def search_name(name):
    return QUERY.get(name, re.sub(r" (Group|Company|Pharmaceuticals|Corporation|& Company)$", "", name))


def quarters():
    day = START
    while day <= END:
        nxt = date(day.year + (day.month + 2) // 12, (day.month + 2) % 12 + 1, 1)
        yield day, min(nxt - timedelta(days=1), END)
        day = nxt


def fetch(client, company, first, last):
    spanish = company["ticker"].endswith(".MC")
    edition = "hl=es&gl=ES&ceid=ES:es" if spanish else "hl=en-US&gl=US&ceid=US:en"
    path = DATA / "cache" / f"{re.sub(r'[^A-Za-z0-9]+', '_', company['ticker'])}_{first}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8")), False
    q = f'"{search_name(company["name"])}" after:{first - timedelta(days=1)} before:{last + timedelta(days=1)}'
    r = client.get(f"https://news.google.com/rss/search?q={quote(q)}&{edition}")
    r.raise_for_status()
    items = []
    for e in ET.fromstring(r.content).iter("item"):
        source = e.findtext("source") or ""
        items.append({"title": e.findtext("title", "").removesuffix(f" - {source}"), "source": source,
                      "published": parsedate_to_datetime(e.findtext("pubDate")).astimezone(timezone.utc).isoformat()})
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")
    return items, True


def download():
    failed = []
    with httpx.Client(headers={"User-Agent": "Mozilla/5.0"}, timeout=30, follow_redirects=True) as client:
        for company in universe():
            for first, last in quarters():
                try:
                    if fetch(client, company, first, last)[1]:
                        time.sleep(0.6)
                except (httpx.HTTPError, ET.ParseError) as exc:
                    failed.append(f"{company['ticker']} {first}: {type(exc).__name__}")
                    time.sleep(5)
            if len(failed) > 20:
                break
    return failed


def candidates(per_quarter=1, seed=7):
    """Por empresa y trimestre, un titular con palabra de acontecimiento, elegido al azar."""
    rng, out = random.Random(seed), []
    for company in universe():
        name = search_name(company["name"]).split()[0].lower()
        for first, _ in quarters():
            path = DATA / "cache" / f"{re.sub(r'[^A-Za-z0-9]+', '_', company['ticker'])}_{first}.json"
            if not path.exists():
                continue
            pool = []
            for item in json.loads(path.read_text(encoding="utf-8")):
                day = datetime.fromisoformat(item["published"]).date()
                title = item["title"]
                if (START <= day <= END and name in title.lower() and STRONG.search(title)
                        and not NOISE.search(title)):
                    pool.append(item)
            for item in rng.sample(pool, min(per_quarter, len(pool))):
                key = hashlib.sha1(f"{company['ticker']}|{item['title']}".encode()).hexdigest()[:10]
                out.append({"id": key, "ticker": company["ticker"], "company": company["name"],
                            "sector": company["sector"], **item})
    rng.shuffle(out)
    return out
