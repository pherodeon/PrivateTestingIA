import random
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from PIL import Image, ImageDraw


def make_photos(folder: Path, n: int, seed: int = 0, no_exif: int = 0) -> list[Path]:
    """Crea ``n`` JPEG de prueba con fecha EXIF (orientaciones mezcladas)."""
    rnd = random.Random(seed)
    folder.mkdir(parents=True, exist_ok=True)
    base = datetime(2025, 7, 1, 9, 0, 0)
    paths = []
    for i in range(n):
        w, h = rnd.choice([(600, 400), (400, 600), (600, 450), (450, 600), (500, 500)])
        color = tuple(rnd.randrange(40, 220) for _ in range(3))
        img = Image.new("RGB", (w, h), color)
        d = ImageDraw.Draw(img)
        d.rectangle([w // 4, h // 4, 3 * w // 4, 3 * h // 4], outline="white", width=6)
        d.text((10, 10), f"{i:03d}", fill="white")
        exif = Image.Exif()
        if i >= no_exif:
            exif.get_ifd(0x8769)[36867] = (base + timedelta(minutes=7 * i)).strftime("%Y:%m:%d %H:%M:%S")
        # nombres desordenados para comprobar el orden por fecha
        p = folder / f"IMG_{(i * 37) % 1000:04d}_{i}.jpg"
        img.save(p, "JPEG", quality=85, exif=exif)
        paths.append(p)
    return paths


@pytest.fixture
def photos_dir(tmp_path):
    return tmp_path / "fotos"


@pytest.fixture
def app_client(tmp_path):
    from fastapi.testclient import TestClient

    from collage.api import create_app
    from collage.config import AppConfig

    cfg = AppConfig(data_dir=tmp_path / "data", allowed_roots=[tmp_path], workers=2)
    cfg.data_dir.mkdir(parents=True)
    app = create_app(cfg)
    with TestClient(app) as client:
        yield client
