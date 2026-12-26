"""Regresión del error «box offset can't be negative» y robustez de la exportación."""
import random

from PIL import Image

from collage import imaging
from conftest import make_photos
from test_api import create_and_import, wait_job

# Casos reales en los que la fórmula anterior daba un origen de -1e-13 (foto que encaja
# justo en la celda con zoom 1): (ancho foto, alto foto, ancho celda, alto celda)
REGRESSION_CASES = [(4726, 1964, 2520, 2291), (957, 4728, 2849, 1652), (2423, 1591, 1878, 2210)]


def _valid(box, pw, ph):
    x0, y0, x1, y1 = box
    return 0 <= x0 < x1 <= pw and 0 <= y0 < y1 <= ph


def test_crop_box_regression_cases_not_negative():
    for pw, ph, cw, ch in REGRESSION_CASES:
        assert _valid(imaging.crop_box(pw, ph, cw, ch, 0.5, 0.5, 1.0), pw, ph)


def test_crop_box_random_always_inside_photo():
    rnd = random.Random(1)
    for _ in range(50_000):
        pw, ph = rnd.randint(1, 8000), rnd.randint(1, 8000)
        cw, ch = rnd.randint(1, 4000), rnd.randint(1, 4000)
        cx, cy = rnd.uniform(-0.5, 1.5), rnd.uniform(-0.5, 1.5)
        zoom = rnd.choice([1.0, rnd.uniform(0.5, 4.0)])
        assert _valid(imaging.crop_box(pw, ph, cw, ch, cx, cy, zoom), pw, ph)


def test_crop_box_tolerates_nan():
    assert _valid(imaging.crop_box(800, 600, 300, 300, float("nan"), 0.5, float("nan")), 800, 600)


def test_render_page_with_exact_fit_regression_case(tmp_path):
    pw, ph, cw, ch = REGRESSION_CASES[1]
    src = tmp_path / "exact.jpg"
    Image.new("RGB", (pw, ph), (90, 140, 200)).save(src, quality=80)
    W, H = cw + 20, ch + 20
    spec = {"size": (W, H), "bg": "#ffffff", "format": "jpg", "quality": 90, "dpi": 300,
            "out": str(tmp_path / "out.jpg"),
            "cells": [{"path": str(src), "rot": 0, "width": pw, "height": ph,
                       "rect": {"x": 10 / W, "y": 10 / H, "w": cw / W, "h": ch / H},
                       "crop": {"cx": 0.5, "cy": 0.5, "zoom": 1.0}}]}
    res = imaging.render_page(spec)
    assert res["size"] == [W, H]


def test_render_ignores_wrong_stored_dimensions(tmp_path):
    """Si los metadatos guardados tienen ancho y alto cambiados (p. ej. HEIC), el render
    usa el tamaño real de la imagen y no falla."""
    src = tmp_path / "p.jpg"
    Image.new("RGB", (600, 400), "red").save(src)
    spec = {"size": (500, 500), "bg": "#ffffff", "format": "png", "quality": 92, "dpi": 72,
            "out": str(tmp_path / "o.png"),
            "cells": [{"path": str(src), "rot": 0, "width": 400, "height": 600,
                       "rect": {"x": 0, "y": 0, "w": 1, "h": 1}, "crop": {}}]}
    imaging.render_page(spec)


def test_export_skips_broken_page_and_continues(app_client, photos_dir, tmp_path):
    c = app_client
    pid, _ = create_and_import(c, photos_dir, 12)
    p = c.post(f"/api/projects/{pid}/generate", json={"scope": "all"}).json()
    assert len(p["pages"]) == 2
    # Corromper una foto de la página 2 después de importar (existe pero es ilegible)
    victim = p["photos"][p["pages"][1]["photo_ids"][0]]
    with open(victim["path"], "wb") as fh:
        fh.write(b"esto no es un jpeg")
    out = tmp_path / "salida"
    j = wait_job(c, c.post(f"/api/projects/{pid}/export",
                           json={"dest": "both", "folder": str(out)}).json()["job_id"])
    assert j["status"] == "done", j
    assert j["result"]["files"] == ["verano2026_001.jpg"]
    assert [s["page"] for s in j["result"]["skipped"]] == [2]
    assert victim["filename"] in j["result"]["skipped"][0]["reason"]
    assert "omitida" in j["message"]
    assert (out / "verano2026_001.jpg").exists()
    # El ZIP contiene solo la página buena
    assert c.get(f"/api/jobs/{j['id']}/download").status_code == 200


def test_export_empty_page_is_skipped(app_client, photos_dir):
    c = app_client
    pid, _ = create_and_import(c, photos_dir, 6)
    p = c.post(f"/api/projects/{pid}/generate", json={"scope": "all"}).json()
    r = c.post(f"/api/projects/{pid}/ops", json={"rev": p["rev"], "ops": [{"op": "insert_page", "index": 1, "n": 4}]})
    assert r.status_code == 200
    j = wait_job(c, c.post(f"/api/projects/{pid}/export", json={"dest": "zip"}).json()["job_id"])
    assert j["status"] == "done"
    assert j["result"]["skipped"] == [{"page": 2, "reason": "página vacía"}]
    assert len(j["result"]["files"]) == 1
