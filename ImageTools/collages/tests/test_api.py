import time
import zipfile

from PIL import Image

from collage import imaging
from conftest import make_photos


def wait_job(client, job_id, timeout=60):
    t = time.time()
    while time.time() - t < timeout:
        j = client.get(f"/api/jobs/{job_id}").json()
        if j["status"] != "running":
            return j
        time.sleep(0.1)
    raise TimeoutError


def create_and_import(client, folder, n=23, **kw):
    make_photos(folder, n, **kw)
    r = client.post("/api/projects", json={"name": "verano2026", "source": {"type": "folder", "path": str(folder)}})
    assert r.status_code == 201, r.text
    pid = r.json()["id"]
    j = wait_job(client, client.post(f"/api/projects/{pid}/import").json()["job_id"])
    assert j["status"] == "done", j
    return pid, j


def test_full_flow(app_client, photos_dir, tmp_path):
    c = app_client
    pid, job = create_and_import(c, photos_dir, 23, no_exif=2)
    assert job["result"]["added"] == 23
    assert len(job["result"]["no_exif"]) == 2

    p = c.post(f"/api/projects/{pid}/generate", json={"scope": "all"}).json()
    assert [len(pg["photo_ids"]) for pg in p["pages"]] == [6, 6, 6, 5]

    # Las fotos con EXIF quedan en orden cronológico
    taken = [p["photos"][x]["taken_at"] for pg in p["pages"] for x in sorted(pg["photo_ids"], key=lambda i: p["photos"][i]["taken_at"])]
    assert taken == sorted(taken)

    # Edición: intercambio entre páginas
    a, b = p["pages"][0]["photo_ids"][0], p["pages"][3]["photo_ids"][0]
    r = c.post(f"/api/projects/{pid}/ops", json={"rev": p["rev"], "ops": [{"op": "swap", "a": a, "b": b}]})
    assert r.status_code == 200, r.text
    rev = r.json()["rev"]
    # Conflicto de revisión
    assert c.post(f"/api/projects/{pid}/ops", json={"rev": rev - 1, "ops": []}).status_code == 409

    # Reencuadre con zoom 200 %
    r = c.post(f"/api/projects/{pid}/ops", json={"rev": rev, "ops": [
        {"op": "set_crop", "photo": b, "cx": 0.3, "cy": 0.6, "zoom": 2.0}]})
    assert r.status_code == 200

    alts = c.post(f"/api/projects/{pid}/pages/{p['pages'][1]['id']}/alternatives").json()
    assert len(alts) >= 2 and alts[0]["cells"]

    # Exportación A4 300 dpi -> 2480x3508 con dpi en metadatos
    out = tmp_path / "salida"
    j = wait_job(c, c.post(f"/api/projects/{pid}/export",
                           json={"pages": "1-2", "format": "jpg", "dest": "both", "folder": str(out)}).json()["job_id"])
    assert j["status"] == "done", j
    assert j["result"]["files"] == ["verano2026_001.jpg", "verano2026_002.jpg"]
    with Image.open(out / "verano2026_001.jpg") as im:
        assert im.size == (2480, 3508)
        assert round(im.info["dpi"][0]) == 300
    z = c.get(f"/api/jobs/{j['id']}/download")
    assert z.status_code == 200
    zp = tmp_path / "x.zip"
    zp.write_bytes(z.content)
    assert len(zipfile.ZipFile(zp).namelist()) == 2


def test_missing_photo_blocks_page_export(app_client, photos_dir):
    c = app_client
    pid, _ = create_and_import(c, photos_dir, 6)
    p = c.post(f"/api/projects/{pid}/generate", json={"scope": "all"}).json()
    victim = p["photos"][p["pages"][0]["photo_ids"][0]]["path"]
    import os

    os.remove(victim)
    p = c.get(f"/api/projects/{pid}").json()
    assert any(ph["status"] == "missing" for ph in p["photos"].values())
    j = wait_job(c, c.post(f"/api/projects/{pid}/export", json={"dest": "zip"}).json()["job_id"])
    assert j["result"]["skipped"][0]["page"] == 1


def test_upload_flow(app_client, tmp_path):
    c = app_client
    src = make_photos(tmp_path / "movil", 4)
    pid = c.post("/api/projects", json={"name": "subida", "source": {"type": "upload"}}).json()["id"]
    files = [("files", (p.name, p.read_bytes(), "image/jpeg")) for p in src]
    assert len(c.post(f"/api/projects/{pid}/upload", files=files).json()["saved"]) == 4
    j = wait_job(c, c.post(f"/api/projects/{pid}/import").json()["job_id"])
    assert j["result"]["added"] == 4
    p = c.get(f"/api/projects/{pid}").json()
    assert len(p["tray"]) == 4
    assert c.get(f"/api/photos/{pid}/{p['tray'][0]}/thumb").status_code == 200
    assert c.get(f"/api/photos/{pid}/{p['tray'][0]}/preview?rot=90").status_code == 200


def test_browse_outside_roots_forbidden(app_client):
    assert app_client.get("/api/fs/browse", params={"path": "/etc"}).status_code == 403
    assert app_client.get("/api/fs/browse").json()["dirs"]


def test_crop_fidelity_render_matches_math(tmp_path):
    """El render coloca el punto (cx, cy) de la foto donde predice crop_box (RNF-04)."""
    src = tmp_path / "grad.png"
    W0, H0 = 800, 600
    img = Image.new("RGB", (W0, H0))
    px = img.load()
    for x in range(W0):
        for y in range(H0):
            px[x, y] = (x * 255 // (W0 - 1), y * 255 // (H0 - 1), 0)
    img.save(src)
    spec = {"size": (1000, 1000), "bg": "#ffffff", "format": "png", "quality": 92, "dpi": 300,
            "out": str(tmp_path / "o.png"),
            "cells": [{"path": str(src), "rot": 0, "width": W0, "height": H0,
                       "rect": {"x": 0.1, "y": 0.1, "w": 0.4, "h": 0.6},
                       "crop": {"cx": 0.3, "cy": 0.6, "zoom": 2.0}}]}
    imaging.render_page(spec)
    out = Image.open(tmp_path / "o.png").convert("RGB")
    cw, ch = 400, 600
    box = imaging.crop_box(W0, H0, cw, ch, 0.3, 0.6, 2.0)
    # píxel central de la celda -> coordenada de la foto según crop_box
    sx = box[0] + (box[2] - box[0]) * 0.5
    sy = box[1] + (box[3] - box[1]) * 0.5
    r, g, _ = out.getpixel((100 + cw // 2, 100 + ch // 2))
    assert abs(r - sx * 255 / (W0 - 1)) <= 3
    assert abs(g - sy * 255 / (H0 - 1)) <= 3
