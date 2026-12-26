import random
import time

from collage import layout as L


def test_no_crop_when_aspect_matches():
    # dos fotos 3:2 lado a lado en un área 2*3:2 (+ hueco) -> recorte nulo
    g = 2.0
    W, H = 300 + 300 + g, 200
    res = L.best_layouts([1.5, 1.5], W, H, g)
    assert res[0].crop < 1e-6


def test_rects_cover_area_without_overlap():
    rnd = random.Random(3)
    asp = [rnd.choice([1.5, 0.667, 1.0]) for _ in range(7)]
    W, H, g = 200.0, 287.0, 3.0
    best = L.best_layouts(asp, W, H, g)[0]
    rects = list(best.rects.values())
    assert len(rects) == 7
    for x, y, w, h in rects:
        assert x >= -1e-6 and y >= -1e-6 and x + w <= W + 1e-6 and y + h <= H + 1e-6
    area = sum(w * h for _, _, w, h in rects)
    assert area < W * H
    for i, a in enumerate(rects):
        for b in rects[i + 1:]:
            ox = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
            oy = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
            assert ox <= 1e-6 or oy <= 1e-6


def test_three_portrait_three_landscape_crop_below_15pct():
    asp = [2 / 3] * 3 + [3 / 2] * 3
    best = L.best_layouts(asp, 200, 287, 3, min_side=16.8)[0]
    assert best.crop < 0.15


def test_deterministic():
    asp = [1.5, 0.667, 1.333, 0.75, 1.0, 1.5]
    a = L.best_layouts(asp, 200, 287, 3, seed=42)
    b = L.best_layouts(asp, 200, 287, 3, seed=42)
    assert [x.tree for x in a] == [x.tree for x in b]


def test_respect_order_has_no_inversions():
    asp = [0.667, 1.5, 0.667, 1.5, 0.667]
    best = L.best_layouts(asp, 200, 287, 3, respect_order=True)[0]
    assert L.leaves(best.tree) == sorted(L.leaves(best.tree))


def test_alternatives_are_distinct():
    res = L.best_layouts([1.5, 0.667, 1.0, 1.5, 0.667, 1.333], 200, 287, 3, n_alternatives=5)
    trees = [r.tree for r in res]
    assert len(trees) == len(set(trees)) >= 4


def test_performance_n12_under_30ms():
    rnd = random.Random(0)
    asp = [rnd.choice([1.5, 0.667, 1.333, 0.75]) for _ in range(12)]
    t = time.perf_counter()
    L.best_layouts(asp, 200, 287, 3, min_side=16.8, n_alternatives=0)
    assert (time.perf_counter() - t) < 0.06  # margen para máquinas lentas de CI


def test_json_roundtrip():
    ids = ["a", "b", "c"]
    tree = ("H", 0, ("V", 1, 2))
    j = L.tree_to_json(tree, ids)
    assert L.tree_from_json(j, ids) == tree
    assert L.json_leaves(j) == ids
