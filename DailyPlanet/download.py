"""Descarga feeds RSS y paginas vigiladas a ficheros JSONL en RAW_DIR."""
import csv
import hashlib
import json
import logging
import os
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from urllib.parse import urljoin

import feedparser
import requests
import trafilatura
from bs4 import BeautifulSoup

import config

log = logging.getLogger("download")
DOC_EXT = (".pdf", ".xlsx", ".xls", ".zip", ".docx", ".csv")


def read_rows(path):
    """Filas activas (exe=1) de un CSV separado por ';'."""
    with open(path, encoding="utf-8-sig", errors="replace", newline="") as f:
        return [r for r in csv.DictReader(f, delimiter=";") if (r.get("exe") or "").strip() == "1"]


def normalize_url(url):
    url = (url or "").strip()
    return url if not url or "://" in url else "https://" + url


def make_id(*parts):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "|".join(parts)))


def get(url):
    r = requests.get(url, timeout=config.TIMEOUT, headers={"User-Agent": config.USER_AGENT})
    r.raise_for_status()
    return r


def html_to_text(html):
    return BeautifulSoup(html or "", "html.parser").get_text(" ", strip=True)


def discover_feed(host):
    """Busca el <link rel=alternate> RSS/Atom de una web sin feed configurado."""
    r = get(host)
    for link in BeautifulSoup(r.content, "html.parser").find_all("link", href=True):
        if (link.get("type") or "").lower() in ("application/rss+xml", "application/atom+xml"):
            return urljoin(r.url, link["href"])
    return None


def guess_feed(host):
    """Prueba las rutas de feed habituales."""
    for suffix in ("feed/", "rss", "rss.xml", "feed.xml"):
        url = urljoin(host.rstrip("/") + "/", suffix)
        try:
            if feedparser.parse(get(url).content).entries:
                return url
        except requests.RequestException:
            pass
    return None


def find_feed(host):
    try:
        found = discover_feed(host)
    except requests.RequestException:  # portada bloqueada: el feed puede no estarlo
        found = None
    return found or guess_feed(host)


def entry_date(entry):
    t = entry.get("published_parsed") or entry.get("updated_parsed")
    return datetime(*t[:6], tzinfo=timezone.utc).isoformat() if t else None


def full_text(url, fallback):
    try:
        text = trafilatura.extract(get(url).content, url=url) or ""
    except Exception as exc:  # muro de pago, 403...: nos quedamos con el resumen
        log.debug("Sin texto completo %s: %s", url, exc)
        text = ""
    return text if len(text) > len(fallback) else fallback


def fetch_feed(row, seen):
    host = normalize_url(row.get("host"))
    url = normalize_url(row.get("rss_feed")) or find_feed(host)
    if not url:
        raise ValueError("no se encontro feed RSS")
    feed = feedparser.parse(get(url).content)
    if not feed.entries:
        raise ValueError(f"feed sin entradas ({url})")
    out = []
    for e in feed.entries[: config.MAX_PER_FEED]:
        link = clean_url(e.get("link") or "")
        if not link or make_id(link) in seen:
            continue
        content = e.get("content") or [{}]
        summary = html_to_text(content[0].get("value") or e.get("summary"))
        out.append({
            "id": make_id(link), "source_url": link, "title": html_to_text(e.get("title")),
            "raw_text": full_text(link, summary), "published_at": entry_date(e),
            "kind": "rss", "source": host, "tags": row.get("tags"),
            "scope": row.get("scope"), "lang": row.get("lang"),
        })
    return out


def fetch_page(row, seen):
    """Genera un registro nuevo solo si cambia el texto o la lista de documentos."""
    url = normalize_url(row.get("website"))
    r = get(url)
    soup = BeautifulSoup(r.content, "html.parser")
    docs = sorted({urljoin(r.url, a["href"]) for a in soup.find_all("a", href=True)
                   if a["href"].split("?")[0].lower().endswith(DOC_EXT)})
    text = trafilatura.extract(r.content, url=url) or ""
    if not text and not docs:
        raise ValueError("pagina sin contenido extraible (requiere JavaScript?)")
    raw = "\n".join([text, *docs]).strip()
    rec_id = make_id(url, hashlib.sha256(raw.encode()).hexdigest())
    if rec_id in seen:
        return []
    title = soup.title.get_text(strip=True) if soup.title else row.get("dir")
    return [{
        "id": rec_id, "source_url": url, "title": title, "raw_text": raw,
        "published_at": None, "kind": "web", "source": row.get("entidad"),
        "documents": docs,
    }]


def clean_url(url):
    """Sin fragmento (#utm_...), para no duplicar la misma noticia."""
    return url.split("#")[0]


def seen_urls():
    urls = set()
    for path in config.RAW_DIR.glob("*.jsonl"):
        with open(path, encoding="utf-8") as f:
            urls.update(clean_url(json.loads(line)["source_url"]) for line in f if line.strip())
    return urls


def seen_ids():
    ids = set()
    for path in config.RAW_DIR.glob("*.jsonl"):
        with open(path, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    rec = json.loads(line)
                    ids.add(rec["id"])
                    if rec["kind"] != "web":
                        ids.add(make_id(clean_url(rec["source_url"])))
    return ids


def run():
    config.RAW_DIR.mkdir(parents=True, exist_ok=True)
    seen = seen_ids()
    jobs = [(fetch_feed, r, r.get("host")) for r in read_rows(config.RSS_CSV) + read_rows(config.RSS_EXTRA_CSV)]
    jobs += [(fetch_page, r, r.get("website")) for r in read_rows(config.WEB_CSV)]

    def work(job):
        func, row, name = job
        try:
            return name, func(row, seen), None
        except Exception as exc:  # una fuente caida no detiene el resto
            return name, [], f"{type(exc).__name__}: {exc}"

    records, errors = {}, []
    with ThreadPoolExecutor(config.WORKERS) as pool:
        for name, found, error in pool.map(work, jobs):
            if error:
                errors.append((name, error))
                log.warning("%s -> %s", name, error)
            for rec in found:
                records.setdefault(rec["id"], rec)

    stamp = datetime.now(timezone.utc)
    if records:
        path = config.RAW_DIR / f"news_{stamp:%Y%m%d_%H%M%S_%f}.jsonl"
        tmp = path.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            for rec in records.values():
                rec["downloaded_at"] = stamp.isoformat()
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        os.replace(tmp, path)
    log.info("Fuentes: %d, fallidas: %d, registros nuevos: %d", len(jobs), len(errors), len(records))
    return {"sources": len(jobs), "errors": errors, "new": len(records)}


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    run()
