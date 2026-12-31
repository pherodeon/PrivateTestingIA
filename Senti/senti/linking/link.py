"""Que empresa o mercado toca cada noticia y que noticias son repeticiones."""
import re
from datetime import timedelta

import numpy as np


def link(title, body, target):
    """(regla, relevancia 0-2) o None."""
    title, body = title or "", body or ""
    if target.kind == "equity":
        if target.exclude and re.search(target.exclude, title):
            return None
        rx = r"(?<!\w)(?:" + "|".join(map(re.escape, target.aliases)) + r")(?!\w)"
        if re.search(rx, title):
            return "alias_titulo", 2
        return ("alias_texto", 1) if len(re.findall(rx, body)) >= 2 else None
    head = f"{title} {body[:2000]}"
    if re.search(target.keywords, f"{title} {body[:1200]}") and re.search(target.region, head):
        return "energia_y_espana", 2 if re.search(target.keywords, title) else 1
    return None


def group_duplicates(docs, threshold=0.93, days=5):
    """docs: [(doc_id, available_at, vector)] -> {doc_id: id del primer documento de su grupo}."""
    docs = sorted(docs, key=lambda d: (d[1], d[0]))
    groups, start, window = {}, 0, timedelta(days=days)
    unit = [None if v is None else v / (np.linalg.norm(v) or 1) for _, _, v in docs]
    for i, (doc_id, when, _) in enumerate(docs):
        while docs[start][1] < when - window:
            start += 1
        groups[doc_id] = doc_id
        previous = [j for j in range(start, i) if unit[j] is not None]
        if unit[i] is not None and previous:
            sims = np.stack([unit[j] for j in previous]) @ unit[i]
            best = int(np.argmax(sims))
            if sims[best] >= threshold:
                groups[doc_id] = groups[docs[previous[best]][0]]
    return groups
