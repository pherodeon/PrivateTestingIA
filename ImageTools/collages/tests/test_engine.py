import time

import pytest

from collage import engine
from collage.models import Settings, parse_page_ranges


def fake_project(n: int, n_per_page: int = 6) -> dict:
    photos = {}
    for i in range(n):
        w, h = (600, 400) if i % 3 else (400, 600)
        pid = f"p{i:04d}"
        photos[pid] = {"id": pid, "path": f"/x/{pid}.jpg", "filename": f"{pid}.jpg",
                       "taken_at": f"2025-07-01T{9 + i // 60:02d}:{i % 60:02d}:00",
                       "width": w, "height": h, "rotation_user": 0, "status": "ok"}
    return {"id": "t", "rev": 0, "photos": photos, "pages": [], "tray": sorted(photos),
            "settings": Settings(n_per_page=n_per_page).model_dump()}


def counts(p):
    return [len(engine.page_pids(pg)) for pg in p["pages"]]


def order(p):
    out = []
    for pg in p["pages"]:
        out += engine.sort_pids(p, engine.page_pids(pg))
    return out


def test_generate_23_photos_n6():
    p = fake_project(23)
    engine.generate(p)
    assert counts(p) == [6, 6, 6, 5]
    assert order(p) == sorted(p["photos"])
    assert p["tray"] == []
    engine.check_invariant(p)


def test_generate_2000_under_10s():
    p = fake_project(2000)
    t = time.perf_counter()
    engine.generate(p)
    assert time.perf_counter() - t < 10
    assert len(p["pages"]) == 334


def test_set_page_n_shift_pulls_from_next_and_respects_lock():
    p = fake_project(30)
    engine.generate(p)  # 5 páginas de 6
    p["pages"][3]["locked"] = True
    locked_before = engine.page_pids(p["pages"][3])
    engine.apply_op(p, {"op": "set_page_n", "page": p["pages"][1]["id"], "n": 8, "mode": "shift"})
    assert counts(p)[:3] == [6, 8, 4]
    assert engine.page_pids(p["pages"][3]) == locked_before
    assert order(p)[:18] == sorted(p["photos"])[:18]
    engine.check_invariant(p)


def test_set_page_n_shift_smaller_creates_page_before_lock():
    p = fake_project(18)
    engine.generate(p)  # 3 páginas
    p["pages"][2]["locked"] = True
    engine.apply_op(p, {"op": "set_page_n", "page": p["pages"][0]["id"], "n": 4, "mode": "shift"})
    assert counts(p) == [4, 6, 2, 6]
    engine.check_invariant(p)


def test_set_page_n_local_uses_tray():
    p = fake_project(12)
    engine.generate(p)
    pg = p["pages"][0]
    engine.apply_op(p, {"op": "set_page_n", "page": pg["id"], "n": 4, "mode": "local"})
    assert counts(p) == [4, 6] and len(p["tray"]) == 2
    engine.apply_op(p, {"op": "set_page_n", "page": pg["id"], "n": 5, "mode": "local"})
    assert counts(p) == [5, 6] and len(p["tray"]) == 1
    engine.check_invariant(p)


def test_insert_page_and_fill_from_tray():
    p = fake_project(24)
    engine.generate(p)
    engine.apply_op(p, {"op": "remove_to_tray", "photo": engine.page_pids(p["pages"][0])[0]})
    engine.apply_op(p, {"op": "insert_page", "index": 3, "n": 6})
    new_id = p["pages"][3]["id"]
    assert counts(p) == [5, 6, 6, 0, 6]
    engine.apply_op(p, {"op": "add_from_tray", "page": new_id, "photo": p["tray"][0]})
    assert counts(p) == [5, 6, 6, 1, 6]
    engine.check_invariant(p)


def test_swap_between_pages_and_replace_from_tray():
    p = fake_project(12)
    engine.generate(p)
    a = engine.page_pids(p["pages"][0])[0]
    b = engine.page_pids(p["pages"][1])[2]
    engine.apply_op(p, {"op": "swap", "a": a, "b": b})
    assert b in engine.page_pids(p["pages"][0]) and a in engine.page_pids(p["pages"][1])
    engine.apply_op(p, {"op": "remove_to_tray", "photo": a})
    engine.apply_op(p, {"op": "replace_from_tray", "photo": b, "tray_photo": a})
    assert a in engine.page_pids(p["pages"][0]) and b in p["tray"]
    engine.check_invariant(p)


def test_locked_page_rejects_edits():
    p = fake_project(12)
    engine.generate(p)
    p["pages"][0]["locked"] = True
    with pytest.raises(engine.OpError):
        engine.apply_op(p, {"op": "remove_to_tray", "photo": engine.page_pids(p["pages"][0])[0]})


def test_delete_and_move_page():
    p = fake_project(18)
    engine.generate(p)
    ids = [pg["id"] for pg in p["pages"]]
    engine.apply_op(p, {"op": "move_page", "page": ids[0], "to": 2})
    assert [pg["id"] for pg in p["pages"]] == [ids[1], ids[2], ids[0]]
    engine.apply_op(p, {"op": "delete_page", "page": ids[1]})
    assert len(p["pages"]) == 2 and len(p["tray"]) == 6
    engine.check_invariant(p)


def test_rotate_changes_aspect():
    p = fake_project(6)
    engine.generate(p)
    pid = engine.page_pids(p["pages"][0])[0]
    a0 = engine.aspect(p, pid)
    engine.apply_op(p, {"op": "rotate_photo", "photo": pid, "deg": 90})
    assert abs(engine.aspect(p, pid) - 1 / a0) < 1e-9


def test_page_cells_normalized_inside_margins():
    p = fake_project(6)
    engine.generate(p)
    cells = engine.page_cells(p, p["pages"][0])
    st = Settings(**p["settings"])
    mx = 5 / 210
    for c in cells:
        r = c["rect"]
        assert r["x"] >= mx - 1e-9 and r["x"] + r["w"] <= 1 - mx + 1e-9


def test_parse_page_ranges():
    assert parse_page_ranges("1-3, 5", 10) == [0, 1, 2, 4]
    assert parse_page_ranges("", 3) == [0, 1, 2]
    assert parse_page_ranges("9-12", 10) == [8, 9]
