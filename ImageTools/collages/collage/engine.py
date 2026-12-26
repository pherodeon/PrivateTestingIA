"""Lógica de proyecto: reparto en páginas, maquetación y operaciones de edición.

El proyecto es un ``dict`` serializable a JSON (ver ``storage.py``)::

    {
      "photos": {pid: {...}}, "pages": [{"id", "n", "tree", "crops", "locked", "edited"}],
      "tray": [pid, ...], "settings": {...}, "rev": int, ...
    }

Invariante: cada foto con estado distinto de "error" está exactamente en un sitio,
o en una celda de una página o en la bandeja.
"""
from __future__ import annotations

import uuid

from . import layout as L
from .models import Settings


class OpError(ValueError):
    pass


# ---------------------------------------------------------------- utilidades

def settings_of(project: dict) -> Settings:
    return Settings(**project["settings"])


def photo_sort_key(project: dict, pid: str):
    p = project["photos"][pid]
    return (p.get("taken_at") or "", p.get("filename") or "", pid)


def sort_pids(project: dict, pids) -> list[str]:
    return sorted(pids, key=lambda pid: photo_sort_key(project, pid))


def aspect(project: dict, pid: str) -> float:
    p = project["photos"][pid]
    w, h = p["width"], p["height"]
    if p.get("rotation_user", 0) % 180 == 90:
        w, h = h, w
    return w / h if h else 1.0


def page_pids(page: dict) -> list[str]:
    return L.json_leaves(page.get("tree"))


def new_page(n: int) -> dict:
    return {"id": uuid.uuid4().hex[:10], "n": n, "tree": None, "crops": {}, "locked": False, "edited": False}


def find_page(project: dict, page_id: str) -> tuple[int, dict]:
    for i, pg in enumerate(project["pages"]):
        if pg["id"] == page_id:
            return i, pg
    raise OpError(f"Página no encontrada: {page_id}")


def locate(project: dict, pid: str):
    """Devuelve ('page', idx) | ('tray', idx) | (None, None)."""
    for i, pg in enumerate(project["pages"]):
        if pid in page_pids(pg):
            return "page", i
    if pid in project["tray"]:
        return "tray", project["tray"].index(pid)
    return None, None


def tray_insert(project: dict, pids):
    tray = set(project["tray"])
    tray.update(pids)
    project["tray"] = sort_pids(project, tray)


def area(settings: Settings):
    """Área útil (x, y, w, h), espaciado y lado mínimo, todo en mm."""
    pw, ph = settings.page_mm()
    m = settings.to_mm(settings.margin)
    g = settings.to_mm(settings.spacing)
    return (m, m, pw - 2 * m, ph - 2 * m), g, 0.08 * min(pw, ph), (pw, ph)


# ---------------------------------------------------------------- maquetación

def layout_page(project: dict, page: dict, pids: list[str] | None = None, weights: dict | None = None) -> None:
    """Calcula la mejor plantilla para las fotos de la página (o ``pids``)."""
    if pids is None:
        pids = page_pids(page)
    pids = sort_pids(project, pids)
    if not pids:
        page["tree"] = None
        page["crops"] = {}
        return
    st = settings_of(project)
    (x, y, w, h), g, min_side, _ = area(st)
    asp = [aspect(project, p) for p in pids]
    best = L.best_layouts(
        asp, w, h, g, min_side=min_side, respect_order=st.respect_reading_order,
        weights=weights, seed=L.make_seed(pids), n_alternatives=0,
    )[0]
    page["tree"] = L.tree_to_json(best.tree, pids)
    page["crops"] = {k: v for k, v in page.get("crops", {}).items() if k in pids}


def alternatives(project: dict, page: dict, weights: dict | None = None, k: int = 5) -> list[dict]:
    pids = sort_pids(project, page_pids(page))
    if not pids:
        return []
    st = settings_of(project)
    (x, y, w, h), g, min_side, _ = area(st)
    asp = [aspect(project, p) for p in pids]
    res = L.best_layouts(asp, w, h, g, min_side=min_side, respect_order=st.respect_reading_order,
                         weights=weights, seed=L.make_seed(pids), n_alternatives=k)
    current = page.get("tree")
    out = []
    for lay in res:
        tj = L.tree_to_json(lay.tree, pids)
        out.append({"tree": tj, "score": round(lay.score, 4), "crop": round(lay.crop, 4),
                    "current": tj == current, "cells": _cells_for(project, tj, {}, st)})
    return out


def _cells_for(project: dict, tree_json, crops: dict, st: Settings) -> list[dict]:
    if not tree_json:
        return []
    (x, y, w, h), g, _, (pw, ph) = area(st)
    pids = L.json_leaves(tree_json)
    tree = L.tree_from_json(tree_json, pids)
    asp = [aspect(project, p) for p in pids]
    rects = L.compute_rects(tree, asp, x, y, w, h, g)
    if rects is None:  # el área no admite este árbol: rejilla de emergencia
        tree = L._grid((len(pids),), "H", "V")
        rects = L.compute_rects(tree, asp, x, y, w, h, g) or {}
    cells = []
    for i, pid in enumerate(pids):
        if i not in rects:
            continue
        rx, ry, rw, rh = rects[i]
        c = crops.get(pid) or {"cx": 0.5, "cy": 0.5, "zoom": 1.0}
        cells.append({"photo_id": pid,
                      "rect": {"x": rx / pw, "y": ry / ph, "w": rw / pw, "h": rh / ph},
                      "crop": c})
    return cells


def page_cells(project: dict, page: dict) -> list[dict]:
    return _cells_for(project, page.get("tree"), page.get("crops", {}), settings_of(project))


# ---------------------------------------------------------------- generación

def generate(project: dict, scope: str = "all", weights: dict | None = None) -> None:
    st = settings_of(project)
    if scope == "unedited":
        for pg in project["pages"]:
            if not pg["edited"] and not pg["locked"]:
                layout_page(project, pg, weights=weights)
        return
    usable = [pid for pid, p in project["photos"].items() if p.get("status") != "error"]
    pids = sort_pids(project, usable)
    n = st.n_per_page
    pages = []
    for i in range(0, len(pids), n):
        pg = new_page(n)
        layout_page(project, pg, pids[i:i + n], weights=weights)
        pages.append(pg)
    project["pages"] = pages
    project["tray"] = []


# ---------------------------------------------------------------- operaciones

def _mark(pg: dict):
    pg["edited"] = True


def _check_unlocked(pg: dict):
    if pg["locked"]:
        raise OpError("La página está bloqueada")


def _reflow_segment(project: dict, start: int, new_n: int, weights=None):
    """Modo 'desplazar' de RF-33: reparte en orden cronológico desde ``start``
    hasta la siguiente página bloqueada (excluida) o el final."""
    pages = project["pages"]
    end = start + 1
    while end < len(pages) and not pages[end]["locked"]:
        end += 1
    segment = pages[start:end]
    pool = []
    for pg in segment:
        pool.extend(sort_pids(project, page_pids(pg)))
    segment[0]["n"] = new_n
    default_n = settings_of(project).n_per_page
    new_pages = []
    pos = 0
    for i, pg in enumerate(segment):
        if pos >= len(pool):
            break
        take = pool[pos:pos + pg["n"]]
        pos += len(take)
        old = set(page_pids(pg))
        if set(take) != old or i == 0:
            layout_page(project, pg, take, weights)
            if i == 0:
                _mark(pg)
        new_pages.append(pg)
    while pos < len(pool):
        pg = new_page(default_n)
        take = pool[pos:pos + default_n]
        pos += len(take)
        layout_page(project, pg, take, weights)
        new_pages.append(pg)
    if not new_pages:  # la página inicial siempre se conserva aunque quede vacía
        segment[0]["tree"] = None
        new_pages = [segment[0]]
    project["pages"] = pages[:start] + new_pages + pages[end:]


def apply_op(project: dict, op: dict, weights: dict | None = None) -> set[str]:
    """Aplica una operación. Devuelve los ids de página afectados."""
    kind = op.get("op")
    pages = project["pages"]
    touched: set[str] = set()

    if kind == "swap":
        a, b = op["a"], op["b"]
        la, ia = locate(project, a)
        lb, ib = locate(project, b)
        if la != "page" or lb != "page":
            raise OpError("swap requiere dos fotos colocadas en páginas")
        pa, pb = pages[ia], pages[ib]
        _check_unlocked(pa)
        _check_unlocked(pb)
        if ia == ib:
            tmp = "__tmp__"
            t = L.json_replace_leaf(pa["tree"], a, tmp)
            t = L.json_replace_leaf(t, b, a)
            pa["tree"] = L.json_replace_leaf(t, tmp, b)
        else:
            pa["tree"] = L.json_replace_leaf(pa["tree"], a, b)
            pb["tree"] = L.json_replace_leaf(pb["tree"], b, a)
        for pg in (pa, pb):
            pg["crops"].pop(a, None)
            pg["crops"].pop(b, None)
            _mark(pg)
            touched.add(pg["id"])

    elif kind == "replace_from_tray":
        old, new = op["photo"], op["tray_photo"]
        lo, io = locate(project, old)
        ln, _ = locate(project, new)
        if lo != "page" or ln != "tray":
            raise OpError("replace_from_tray: foto origen en página y destino en bandeja")
        pg = pages[io]
        _check_unlocked(pg)
        pg["tree"] = L.json_replace_leaf(pg["tree"], old, new)
        pg["crops"].pop(old, None)
        project["tray"].remove(new)
        tray_insert(project, [old])
        _mark(pg)
        touched.add(pg["id"])

    elif kind == "remove_to_tray":
        pid = op["photo"]
        loc, i = locate(project, pid)
        if loc != "page":
            raise OpError("La foto no está en ninguna página")
        pg = pages[i]
        _check_unlocked(pg)
        rest = [p for p in page_pids(pg) if p != pid]
        layout_page(project, pg, rest, weights)
        tray_insert(project, [pid])
        _mark(pg)
        touched.add(pg["id"])

    elif kind == "add_from_tray":
        pid = op["photo"]
        _, pg = find_page(project, op["page"])
        _check_unlocked(pg)
        if pid not in project["tray"]:
            raise OpError("La foto no está en la bandeja")
        project["tray"].remove(pid)
        layout_page(project, pg, page_pids(pg) + [pid], weights)
        _mark(pg)
        touched.add(pg["id"])

    elif kind == "move_photo":  # enviar a otra página (sin intercambio)
        pid = op["photo"]
        loc, i = locate(project, pid)
        _, dst = find_page(project, op["page"])
        _check_unlocked(dst)
        if loc == "page":
            src = pages[i]
            if src["id"] == dst["id"]:
                return touched
            _check_unlocked(src)
            layout_page(project, src, [p for p in page_pids(src) if p != pid], weights)
            _mark(src)
            touched.add(src["id"])
        elif loc == "tray":
            project["tray"].remove(pid)
        else:
            raise OpError("Foto no encontrada")
        layout_page(project, dst, page_pids(dst) + [pid], weights)
        _mark(dst)
        touched.add(dst["id"])

    elif kind == "set_page_n":
        idx, pg = find_page(project, op["page"])
        _check_unlocked(pg)
        n = int(op["n"])
        if not 1 <= n <= 12:
            raise OpError("n debe estar entre 1 y 12")
        mode = op.get("mode", "shift")
        if mode == "shift":
            before = {p["id"] for p in pages}
            _reflow_segment(project, idx, n, weights)
            touched |= {p["id"] for p in project["pages"]} | before
        else:
            cur = sort_pids(project, page_pids(pg))
            if n < len(cur):
                keep, out = cur[:n], cur[n:]
                tray_insert(project, out)
            else:
                need = n - len(cur)
                take = project["tray"][:need]
                project["tray"] = project["tray"][need:]
                keep = cur + take
            pg["n"] = n
            layout_page(project, pg, keep, weights)
            _mark(pg)
            touched.add(pg["id"])

    elif kind == "insert_page":
        index = max(0, min(int(op.get("index", len(pages))), len(pages)))
        n = int(op.get("n") or settings_of(project).n_per_page)
        pg = new_page(n)
        pg["edited"] = True
        pages.insert(index, pg)
        touched.add(pg["id"])

    elif kind == "delete_page":
        idx, pg = find_page(project, op["page"])
        _check_unlocked(pg)
        tray_insert(project, page_pids(pg))
        pages.pop(idx)
        touched.add(pg["id"])

    elif kind == "move_page":
        idx, pg = find_page(project, op["page"])
        to = max(0, min(int(op["to"]), len(pages) - 1))
        pages.pop(idx)
        pages.insert(to, pg)
        touched.add(pg["id"])

    elif kind == "set_layout":
        _, pg = find_page(project, op["page"])
        _check_unlocked(pg)
        tree = op["tree"]
        if sorted(L.json_leaves(tree)) != sorted(page_pids(pg)):
            raise OpError("La plantilla no contiene las mismas fotos que la página")
        pg["tree"] = tree
        pg["crops"] = {}
        _mark(pg)
        touched.add(pg["id"])

    elif kind == "set_crop":
        pid = op["photo"]
        loc, i = locate(project, pid)
        if loc != "page":
            raise OpError("La foto no está en ninguna página")
        pg = pages[i]
        _check_unlocked(pg)
        zoom = max(1.0, min(4.0, float(op.get("zoom", 1.0))))
        cx = max(0.0, min(1.0, float(op.get("cx", 0.5))))
        cy = max(0.0, min(1.0, float(op.get("cy", 0.5))))
        pg["crops"][pid] = {"cx": cx, "cy": cy, "zoom": zoom}
        _mark(pg)
        touched.add(pg["id"])

    elif kind == "rotate_photo":
        pid = op["photo"]
        deg = int(op.get("deg", 90))
        ph = project["photos"].get(pid)
        if not ph:
            raise OpError("Foto no encontrada")
        loc, i = locate(project, pid)
        if loc == "page":
            _check_unlocked(pages[i])
        ph["rotation_user"] = (ph.get("rotation_user", 0) + deg) % 360
        if loc == "page":
            pg = pages[i]
            pg["crops"].pop(pid, None)
            layout_page(project, pg, weights=weights)
            _mark(pg)
            touched.add(pg["id"])

    elif kind == "lock_page":
        _, pg = find_page(project, op["page"])
        pg["locked"] = bool(op.get("locked", not pg["locked"]))
        touched.add(pg["id"])

    elif kind == "restore_state":  # usado por deshacer/rehacer del cliente
        state = op["state"]
        project["pages"] = state["pages"]
        project["tray"] = state["tray"]
        for pid, rot in state.get("rotations", {}).items():
            if pid in project["photos"]:
                project["photos"][pid]["rotation_user"] = rot
        touched |= {p["id"] for p in project["pages"]}

    else:
        raise OpError(f"Operación desconocida: {kind}")

    check_invariant(project)
    return touched


def check_invariant(project: dict) -> None:
    seen: dict[str, str] = {}
    for pg in project["pages"]:
        for pid in page_pids(pg):
            if pid in seen:
                raise OpError(f"Foto duplicada: {pid}")
            seen[pid] = pg["id"]
    for pid in project["tray"]:
        if pid in seen:
            raise OpError(f"Foto en página y bandeja: {pid}")
        seen[pid] = "tray"
    expected = {pid for pid, p in project["photos"].items() if p.get("status") != "error"}
    if set(seen) != expected:
        missing = expected - set(seen)
        extra = set(seen) - expected
        raise OpError(f"Inconsistencia de fotos (faltan {len(missing)}, sobran {len(extra)})")
