"""Historico desde BACKFILL_SINCE (API de WordPress y sitemaps). Reanudable e incremental."""
import json
import logging
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor

import trafilatura

import config
import download as dl

log = logging.getLogger("backfill")
STATE_DIR = config.RAW_DIR / "_state"
PAUSE = 1.0  # segundos entre peticiones a una misma web


def polite_get(url, **params):
    for attempt in range(4):
        time.sleep(PAUSE)
        try:
            r = dl.requests.get(url, params=params, timeout=60,
                                headers={"User-Agent": config.USER_AGENT})
            r.raise_for_status()
            return r
        except dl.requests.RequestException as exc:
            code = getattr(exc.response, "status_code", None)
            if attempt == 3 or code in (400, 401, 403, 404, 410):
                raise
            time.sleep(15 * (attempt + 1))


def load_state(name):
    path = STATE_DIR / f"{name}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def save_state(name, state):
    tmp = STATE_DIR / f"{name}.tmp"
    tmp.write_text(json.dumps(state), encoding="utf-8")
    os.replace(tmp, STATE_DIR / f"{name}.json")


def write_batch(name, records):
    if not records:
        return
    path = config.RAW_DIR / f"hist_{name}_{time.time_ns()}.jsonl"
    tmp = path.with_suffix(".tmp")
    now = dl.datetime.now(dl.timezone.utc).isoformat()
    with open(tmp, "w", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps({**rec, "downloaded_at": now}, ensure_ascii=False) + "\n")
    os.replace(tmp, path)


def record(src, url, title, text, published, modified=None):
    return {"id": dl.make_id(url), "source_url": url, "title": title, "raw_text": text,
            "published_at": published, "modified_at": modified, "kind": "history",
            "source": src["name"], "lang": src["lang"]}


def page(src, url):
    """(texto, titulo, fecha) de una pagina; None si no se puede leer."""
    try:
        html = polite_get(url).text
    except dl.requests.RequestException as exc:
        log.debug("%s: %s", url, exc)
        return None
    meta = trafilatura.extract_metadata(html)
    exact = re.search(r'"datePublished"\s*:\s*"([^"]+)"', html)
    date = exact.group(1) if exact else (meta.date if meta else None)
    return trafilatura.extract(html, url=url) or "", (meta.title if meta else None), date


def wordpress(src, seen):
    name, state, total = src["name"], load_state(src["name"]), 0
    cursor = state.get("cursor", f"{config.BACKFILL_SINCE}T00:00:00")
    while True:
        params = {"per_page": 100, "after": cursor, "order": "asc", "orderby": "date",
                  "_fields": "date,date_gmt,modified_gmt,link,title,content,excerpt"}
        if src["category"]:
            params["categories"] = src["category"]
        posts = polite_get(src["url"] + "/wp-json/wp/v2/posts", **params).json()
        if not posts:
            return total
        batch = []
        for p in posts:
            url = dl.clean_url(p["link"])
            if url in seen:
                continue
            text = dl.html_to_text((p.get("content") or {}).get("rendered"))
            if not text:  # la API no expone el cuerpo (pv-magazine): se lee la pagina
                got = page(src, url)
                text = (got and got[0]) or dl.html_to_text(p["excerpt"]["rendered"])
            batch.append(record(src, url, dl.html_to_text(p["title"]["rendered"]), text,
                                p["date_gmt"] + "+00:00", p["modified_gmt"] + "+00:00"))
            seen.add(url)
        write_batch(name, batch)
        total += len(batch)
        if posts[-1]["date"] == cursor:
            return total
        cursor = posts[-1]["date"]
        save_state(name, {"cursor": cursor})
        log.info("%s: +%d (hasta %s)", name, total, cursor[:10])


def sitemap(src, seen):
    name, state = src["name"], load_state(src["name"])
    skip = set(state.get("skip", []))
    index = re.findall(r"<loc>([^<]+)</loc>", polite_get(src["url"]).text)
    pending = []
    for part in index:
        xml = polite_get(part).text
        recent = [(u, m) for u, m in re.findall(
            r"<url>\s*<loc>([^<]+)</loc>\s*<lastmod>([^<]+)</lastmod>", xml)
            if m >= config.BACKFILL_SINCE]
        if not recent:
            break  # los sitemaps van de mas nuevo a mas antiguo
        pending += [u for u, _ in recent if dl.clean_url(u) not in seen and u not in skip]
    log.info("%s: %d paginas pendientes", name, len(pending))
    total, batch = 0, []
    for n, url in enumerate(pending, 1):
        got = page(src, url)
        if got:
            text, title, date = got
            if text and date and date >= config.BACKFILL_SINCE:
                batch.append(record(src, dl.clean_url(url), title, text, date))
            else:
                skip.add(url)
        if len(batch) >= 100 or n == len(pending):
            write_batch(name, batch)
            total += len(batch)
            batch = []
            save_state(name, {"skip": sorted(skip)})
            log.info("%s: %d/%d", name, n, len(pending))
    return total


def run():
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    seen = dl.seen_urls()
    sources = dl.read_rows(config.BACKFILL_CSV)

    def work(src):
        try:
            func = wordpress if src["type"] == "wp" else sitemap
            return src["name"], func(src, seen), None
        except Exception as exc:  # se reanuda en la siguiente ejecucion
            return src["name"], 0, f"{type(exc).__name__}: {exc}"

    with ThreadPoolExecutor(len(sources) or 1) as pool:
        for name, total, error in pool.map(work, sources):
            log.info("FIN %s: %d %s", name, total, error or "")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("trafilatura").setLevel(logging.CRITICAL)
    run()
