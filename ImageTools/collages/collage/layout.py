"""Motor de mosaico adaptativo basado en árboles de cortes guillotina.

Representación interna
----------------------
* Hoja: ``int`` -> índice de la foto dentro de la página (0..N-1, orden cronológico).
* Nodo: ``(kind, a, b)`` con ``kind`` = ``"H"`` (hijos lado a lado) o ``"V"`` (uno encima del otro).

Para un subárbol, el ancho natural en función del alto es afín: ``w = alpha*h + beta``
(``beta`` recoge los huecos de espaciado). Eso permite calcular de forma exacta y en
tiempo lineal las dimensiones con las que cada foto cabe sin recorte; el único
desajuste es entre la proporción natural del árbol y la del área útil, que se reparte
proporcionalmente entre los cortes e introduce recorte.

Puntuación (menor es mejor)::

    S = w1 * recorte_medio + w2 * max(0, Amax/Amin - k) + w3 * desorden
"""
from __future__ import annotations

import hashlib
import random
from dataclasses import dataclass
from functools import lru_cache
from typing import Union

Tree = Union[int, tuple]

INVALID = 1e9


@dataclass
class Layout:
    tree: Tree
    score: float
    rects: dict  # leaf -> (x, y, w, h) en unidades de página
    crop: float = 0.0


# ---------------------------------------------------------------- geometría

def _coeffs(tree: Tree, r: list[float], g: float):
    """Devuelve (alpha, beta) tal que ancho_natural = alpha*alto + beta."""
    if isinstance(tree, int):
        return r[tree], 0.0
    k, a, b = tree
    aa, ba = _coeffs(a, r, g)
    ab, bb = _coeffs(b, r, g)
    if k == "H":
        return aa + ab, ba + bb + g
    alpha = 1.0 / (1.0 / aa + 1.0 / ab)
    beta = alpha * (ba / aa + bb / ab - g)
    return alpha, beta


def _place(tree: Tree, x: float, y: float, w: float, h: float, r, g, out: dict) -> bool:
    if w <= 0 or h <= 0:
        return False
    if isinstance(tree, int):
        out[tree] = (x, y, w, h)
        return True
    k, a, b = tree
    aa, ba = _coeffs(a, r, g)
    ab, bb = _coeffs(b, r, g)
    if k == "H":
        na = aa * h + ba
        nb = ab * h + bb
        avail = w - g
        tot = na + nb
        if na <= 0 or nb <= 0 or avail <= 0:
            return False
        wa = avail * na / tot
        return _place(a, x, y, wa, h, r, g, out) and _place(b, x + wa + g, y, avail - wa, h, r, g, out)
    na = (w - ba) / aa
    nb = (w - bb) / ab
    avail = h - g
    tot = na + nb
    if na <= 0 or nb <= 0 or avail <= 0:
        return False
    ha = avail * na / tot
    return _place(a, x, y, w, ha, r, g, out) and _place(b, x, y + ha + g, w, avail - ha, r, g, out)


def compute_rects(tree: Tree, aspects: list[float], x: float, y: float, w: float, h: float, gap: float):
    """Rectángulos de cada hoja dentro del área (x, y, w, h). None si no es realizable."""
    if tree is None:
        return {}
    out: dict = {}
    if not _place(tree, x, y, w, h, aspects, gap, out):
        return None
    return out


def leaves(tree: Tree) -> list[int]:
    if tree is None:
        return []
    if isinstance(tree, int):
        return [tree]
    return leaves(tree[1]) + leaves(tree[2])


def _inversions(seq: list[int]) -> int:
    n = 0
    for i in range(len(seq)):
        si = seq[i]
        for j in range(i + 1, len(seq)):
            if seq[j] < si:
                n += 1
    return n


def score_tree(tree: Tree, r, W, H, g, min_side, weights) -> tuple[float, dict | None, float]:
    rects = {}
    if not _place(tree, 0.0, 0.0, W, H, r, g, rects):
        return INVALID, None, 1.0
    crop_sum = 0.0
    amin = float("inf")
    amax = 0.0
    penalty = 0.0
    for leaf, (_, _, cw, ch) in rects.items():
        c = cw / ch
        ri = r[leaf]
        crop_sum += 1.0 - (c / ri if c < ri else ri / c)
        a = cw * ch
        if a < amin:
            amin = a
        if a > amax:
            amax = a
        if cw < min_side or ch < min_side:
            penalty += 10.0
    n = len(rects)
    crop = crop_sum / n
    s = weights["w1"] * crop
    if n > 1:
        s += weights["w2"] * max(0.0, amax / amin - weights["k"])
        s += weights["w3"] * _inversions(leaves(tree))
    return s + penalty, rects, crop


# ---------------------------------------------------------------- candidatos

@lru_cache(maxsize=None)
def _compositions(n: int, max_parts: int) -> tuple:
    res = []

    def rec(rem, parts):
        if rem == 0:
            res.append(tuple(parts))
            return
        if len(parts) >= max_parts:
            return
        for k in range(1, rem + 1):
            rec(rem - k, parts + [k])

    rec(n, [])
    return tuple(res)


def _chain(items: list, kind: str) -> Tree:
    """Encadena elementos con cortes del mismo tipo de forma equilibrada."""
    if len(items) == 1:
        return items[0]
    mid = len(items) // 2
    return (kind, _chain(items[:mid], kind), _chain(items[mid:], kind))


def _grid(parts: tuple, inner: str, outer: str) -> Tree:
    idx = 0
    groups = []
    for p in parts:
        groups.append(_chain(list(range(idx, idx + p)), inner))
        idx += p
    return _chain(groups, outer)


def _random_tree(lo: int, hi: int, rng: random.Random) -> Tree:
    if hi - lo == 1:
        return lo
    cut = rng.randint(lo + 1, hi - 1)
    return (rng.choice("HV"), _random_tree(lo, cut, rng), _random_tree(cut, hi, rng))


def candidates(n: int, rng: random.Random, n_random: int = 120) -> list[Tree]:
    if n == 1:
        return [0]
    cands = []
    max_parts = min(4, n)
    for comp in _compositions(n, max_parts):
        cands.append(_grid(comp, "H", "V"))  # filas justificadas
        cands.append(_grid(comp, "V", "H"))  # columnas justificadas
    for _ in range(n_random):
        cands.append(_random_tree(0, n, rng))
    return cands


# ---------------------------------------------------------------- búsqueda local

def _nodes(tree: Tree, path=()):
    if isinstance(tree, int):
        return
    yield path
    yield from _nodes(tree[1], path + (1,))
    yield from _nodes(tree[2], path + (2,))


def _flip(tree: Tree, path) -> Tree:
    if not path:
        k, a, b = tree
        return ("V" if k == "H" else "H", a, b)
    k, a, b = tree
    if path[0] == 1:
        return (k, _flip(a, path[1:]), b)
    return (k, a, _flip(b, path[1:]))


def _swap_leaves(tree: Tree, i: int, j: int) -> Tree:
    if isinstance(tree, int):
        return j if tree == i else i if tree == j else tree
    k, a, b = tree
    return (k, _swap_leaves(a, i, j), _swap_leaves(b, i, j))


def _improve(tree, score, r, W, H, g, min_side, weights, allow_swaps, max_rounds=3):
    n = len(r)
    for _ in range(max_rounds):
        improved = False
        moves = [("f", p) for p in _nodes(tree)]
        if allow_swaps:
            moves += [("s", (i, j)) for i in range(n) for j in range(i + 1, n)]
        for kind, arg in moves:
            t2 = _flip(tree, arg) if kind == "f" else _swap_leaves(tree, *arg)
            s2, _, _ = score_tree(t2, r, W, H, g, min_side, weights)
            if s2 < score - 1e-9:
                tree, score, improved = t2, s2, True
        if not improved:
            break
    return tree, score


# ---------------------------------------------------------------- API pública

DEFAULT_WEIGHTS = {"w1": 1.0, "w2": 0.3, "w3": 0.05, "k": 3.0}


def make_seed(keys: list[str]) -> int:
    h = hashlib.sha1("|".join(keys).encode()).hexdigest()
    return int(h[:12], 16)


def best_layouts(
    aspects: list[float],
    W: float,
    H: float,
    gap: float,
    *,
    min_side: float = 0.0,
    respect_order: bool = False,
    weights: dict | None = None,
    seed: int = 0,
    n_alternatives: int = 5,
) -> list[Layout]:
    """Devuelve la mejor maqueta seguida de hasta ``n_alternatives`` alternativas.

    ``aspects`` son las proporciones ancho/alto de las fotos en orden cronológico.
    ``W``, ``H`` es el área útil (sin márgenes) y ``gap`` el espaciado, en la misma unidad.
    """
    n = len(aspects)
    if n == 0:
        return [Layout(tree=None, score=0.0, rects={})]
    weights = {**DEFAULT_WEIGHTS, **(weights or {})}
    rng = random.Random(seed)
    n_random = 120 if n <= 8 else 80
    scored = []
    seen = set()
    for t in candidates(n, rng, n_random):
        if t in seen:
            continue
        seen.add(t)
        s, rects, crop = score_tree(t, aspects, W, H, gap, min_side, weights)
        if s < INVALID:
            scored.append((s, t))
    if not scored:  # caso extremo: se acepta cualquier maqueta realizable
        t = _grid((n,), "H", "V")
        s, rects, crop = score_tree(t, aspects, W, H, gap, 0.0, weights)
        return [Layout(tree=t, score=s, rects=rects or {}, crop=crop)]
    scored.sort(key=lambda x: x[0])
    # Mejora local sobre los mejores candidatos
    refined = []
    for s, t in scored[: min(3, len(scored))]:
        t2, s2 = _improve(t, s, aspects, W, H, gap, min_side, weights, allow_swaps=not respect_order)
        refined.append((s2, t2))
    pool = refined + scored[3:]
    pool.sort(key=lambda x: x[0])
    out: list[Layout] = []
    used = set()
    for s, t in pool:
        if t in used:
            continue
        used.add(t)
        s, rects, crop = score_tree(t, aspects, W, H, gap, min_side, weights)
        out.append(Layout(tree=t, score=s, rects=rects, crop=crop))
        if len(out) >= n_alternatives + 1:
            break
    return out


# ---------------------------------------------------------------- serialización

def tree_to_json(tree: Tree, ids: list[str]):
    if tree is None:
        return None
    if isinstance(tree, int):
        return {"p": ids[tree]}
    k, a, b = tree
    return {"t": k, "a": tree_to_json(a, ids), "b": tree_to_json(b, ids)}


def tree_from_json(obj, ids: list[str]) -> Tree:
    """Convierte un árbol serializado (con ids de foto) a índices sobre ``ids``."""
    if obj is None:
        return None
    if "p" in obj:
        return ids.index(obj["p"])
    return (obj["t"], tree_from_json(obj["a"], ids), tree_from_json(obj["b"], ids))


def json_leaves(obj) -> list[str]:
    if obj is None:
        return []
    if "p" in obj:
        return [obj["p"]]
    return json_leaves(obj["a"]) + json_leaves(obj["b"])


def json_replace_leaf(obj, old: str, new: str):
    if obj is None:
        return None
    if "p" in obj:
        return {"p": new} if obj["p"] == old else obj
    return {"t": obj["t"], "a": json_replace_leaf(obj["a"], old, new), "b": json_replace_leaf(obj["b"], old, new)}
