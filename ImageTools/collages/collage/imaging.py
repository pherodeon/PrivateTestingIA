"""Lectura de fotos (EXIF, miniaturas) y render final de páginas.

Las funciones de nivel superior se ejecutan en un ``ProcessPoolExecutor``, por eso
reciben y devuelven solo tipos simples.
"""
from __future__ import annotations

import hashlib
import io
import math
import os
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageCms, ImageOps

try:  # HEIC/HEIF (iPhone)
    from pillow_heif import register_heif_opener

    register_heif_opener()
    HEIF = True
except Exception:  # pragma: no cover
    HEIF = False

Image.MAX_IMAGE_PIXELS = 300_000_000

SUPPORTED = {".jpg", ".jpeg", ".png", ".webp"} | ({".heic", ".heif"} if HEIF else set())
THUMB = 400
PREVIEW = 1600
_SRGB = ImageCms.createProfile("sRGB")

_ROT = {90: Image.Transpose.ROTATE_270, 180: Image.Transpose.ROTATE_180, 270: Image.Transpose.ROTATE_90}


def is_supported(path: str | Path) -> bool:
    p = Path(path)
    return p.suffix.lower() in SUPPORTED and not p.name.startswith(".")


def scan_folder(folder: Path, recursive: bool) -> list[Path]:
    it = folder.rglob("*") if recursive else folder.iterdir()
    return sorted(p for p in it if p.is_file() and is_supported(p))


def sha1_file(path: str | Path) -> str:
    h = hashlib.sha1()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _parse_exif_date(value) -> str | None:
    if not value:
        return None
    if isinstance(value, bytes):
        value = value.decode(errors="ignore")
    value = str(value).strip().replace("\x00", "")
    for fmt in ("%Y:%m:%d %H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y:%m:%d %H:%M"):
        try:
            return datetime.strptime(value[:19], fmt).isoformat()
        except ValueError:
            continue
    return None


def to_srgb(img: Image.Image) -> Image.Image:
    icc = img.info.get("icc_profile")
    if icc:
        try:
            src = ImageCms.ImageCmsProfile(io.BytesIO(icc))
            if img.mode not in ("RGB", "RGBA"):
                img = img.convert("RGB")
            img = ImageCms.profileToProfile(img, src, _SRGB, outputMode="RGB")
        except Exception:
            img = img.convert("RGB")
    if img.mode == "RGBA" or (img.mode == "P" and "transparency" in img.info):
        bg = Image.new("RGB", img.size, (255, 255, 255))
        rgba = img.convert("RGBA")
        bg.paste(rgba, mask=rgba.getchannel("A"))
        return bg
    if img.mode != "RGB":
        img = img.convert("RGB")
    return img


def _cache_name(cache_dir: Path, sha1: str, kind: str, rot: int = 0) -> Path:
    return Path(cache_dir) / kind / (f"{sha1}.webp" if not rot else f"{sha1}_r{rot}.webp")


def process_photo(path: str, cache_dir: str) -> dict:
    """Lee metadatos y genera miniatura y vista previa. Nunca lanza excepciones."""
    p = Path(path)
    meta = {"path": str(p), "filename": p.name}
    try:
        sha1 = sha1_file(p)
        meta["sha1"] = sha1
        with Image.open(p) as img:
            exif = img.getexif()
            taken = None
            try:
                taken = _parse_exif_date(exif.get_ifd(0x8769).get(36867))
            except Exception:
                taken = None
            if taken:
                meta["taken_at"], meta["taken_at_source"] = taken, "exif"
            else:
                meta["taken_at"] = datetime.fromtimestamp(p.stat().st_mtime).isoformat(timespec="seconds")
                meta["taken_at_source"] = "mtime"
            orientation = exif.get(274, 1)
            w, h = img.size
            if orientation in (5, 6, 7, 8):
                w, h = h, w
            meta["width"], meta["height"] = w, h
            thumb = _cache_name(Path(cache_dir), sha1, "thumb")
            prev = _cache_name(Path(cache_dir), sha1, "preview")
            if not (thumb.exists() and prev.exists()):
                if img.format == "JPEG":
                    img.draft("RGB", (PREVIEW, PREVIEW))
                im = ImageOps.exif_transpose(img)
                # Orientación real tras aplicar EXIF (en HEIC la etiqueta puede no coincidir)
                if (im.width > im.height) != (w > h) and im.width != im.height:
                    w, h = h, w
                    meta["width"], meta["height"] = w, h
                im = to_srgb(im)
                im.thumbnail((PREVIEW, PREVIEW), Image.Resampling.LANCZOS)
                prev.parent.mkdir(parents=True, exist_ok=True)
                _atomic_save(im, prev, "WEBP", quality=85)
                im.thumbnail((THUMB, THUMB), Image.Resampling.LANCZOS)
                thumb.parent.mkdir(parents=True, exist_ok=True)
                _atomic_save(im, thumb, "WEBP", quality=80)
            else:
                with Image.open(prev) as pv:  # caché existente: su orientación es la buena
                    if (pv.width > pv.height) != (w > h) and pv.width != pv.height and w != h:
                        w, h = h, w
                        meta["width"], meta["height"] = w, h
        meta["status"] = "ok"
    except Exception as exc:  # foto ilegible
        meta["status"] = "error"
        meta["error"] = f"{type(exc).__name__}: {exc}"
        meta.setdefault("width", 1)
        meta.setdefault("height", 1)
    return meta


def _atomic_save(img: Image.Image, dest: Path, fmt: str, **kw) -> None:
    tmp = dest.with_suffix(dest.suffix + f".{os.getpid()}.tmp")
    img.save(tmp, fmt, **kw)
    os.replace(tmp, dest)


def cached_image(cache_dir: Path, sha1: str, kind: str, rot: int = 0) -> Path | None:
    """Ruta de la miniatura/vista previa, generando la versión rotada si hace falta."""
    base = _cache_name(cache_dir, sha1, kind)
    if not base.exists():
        return None
    rot %= 360
    if not rot:
        return base
    dest = _cache_name(cache_dir, sha1, kind, rot)
    if not dest.exists():
        with Image.open(base) as im:
            _atomic_save(im.transpose(_ROT[rot]), dest, "WEBP", quality=85)
    return dest


# ---------------------------------------------------------------- render

def crop_box(pw: float, ph: float, cw: float, ch: float, cx: float, cy: float, zoom: float):
    """Región visible de la foto (en px de la foto) para una celda cw x ch.

    Debe coincidir con ``cropBox`` de ``static/app.js``.
    """
    if pw <= 0 or ph <= 0 or cw <= 0 or ch <= 0:
        raise ValueError(f"Dimensiones no válidas: foto {pw}x{ph}, celda {cw}x{ch}")
    zoom = zoom if math.isfinite(zoom) else 1.0
    cx = cx if math.isfinite(cx) else 0.5
    cy = cy if math.isfinite(cy) else 0.5
    s = max(cw / pw, ch / ph) * max(1.0, zoom)
    # La región visible nunca puede ser mayor que la foto. Con zoom 1 y la foto encajando
    # justo en la celda, cw/s puede salir pw*(1+1e-16) por redondeo, y el origen
    # quedaría en -1e-13: Pillow lo rechaza con «box offset can't be negative».
    vw, vh = min(cw / s, pw), min(ch / s, ph)
    x = min(max(cx * pw, vw / 2), pw - vw / 2)
    y = min(max(cy * ph, vh / 2), ph - vh / 2)
    x0 = min(max(0.0, x - vw / 2), pw - vw)
    y0 = min(max(0.0, y - vh / 2), ph - vh)
    x0, y0 = max(0.0, x0), max(0.0, y0)
    return (x0, y0, min(pw, x0 + vw), min(ph, y0 + vh))


def load_oriented(path: str, rotation_user: int = 0, need: tuple[int, int] | None = None) -> Image.Image:
    img = Image.open(path)
    if need and img.format == "JPEG":
        side = max(need)
        img.draft("RGB", (side, side))
    img = ImageOps.exif_transpose(img)
    img = to_srgb(img)
    rot = rotation_user % 360
    if rot:
        img = img.transpose(_ROT[rot])
    return img


def hex_to_rgb(color: str) -> tuple[int, int, int]:
    c = color.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


class RenderError(Exception):
    """Error al renderizar una celda (lleva el nombre de la foto en el mensaje)."""


def _render_cell(canvas: Image.Image, c: dict, W: int, H: int) -> None:
    r = c["rect"]
    x0 = min(max(0, round(r["x"] * W)), W - 1)
    y0 = min(max(0, round(r["y"] * H)), H - 1)
    x1 = min(W, max(x0 + 1, round((r["x"] + r["w"]) * W)))
    y1 = min(H, max(y0 + 1, round((r["y"] + r["h"]) * H)))
    cw, ch = x1 - x0, y1 - y0
    crop = c.get("crop") or {}
    zoom = max(1.0, float(crop.get("zoom", 1.0)))
    # Tamaño necesario de la imagen completa a la escala final (para decodificar JPEG reducido)
    pw0, ph0 = max(1, c.get("width") or 1), max(1, c.get("height") or 1)
    if c.get("rot", 0) % 180 == 90:
        pw0, ph0 = ph0, pw0
    s_need = max(cw / pw0, ch / ph0) * zoom
    side = max(math.ceil(pw0 * s_need), math.ceil(ph0 * s_need)) + 2
    with load_oriented(c["path"], c.get("rot", 0), (side, side)) as img:
        pw, ph = img.size  # tamaño real: no se confía en los metadatos guardados
        box = crop_box(pw, ph, cw, ch, float(crop.get("cx", 0.5)), float(crop.get("cy", 0.5)), zoom)
        tile = img.resize((cw, ch), Image.Resampling.LANCZOS, box=box)
    canvas.paste(tile, (x0, y0))


def render_page(spec: dict) -> dict:
    """Renderiza una página. ``spec``: size, bg, cells[{path, rot, rect, crop, width, height}],
    out, format, quality, dpi."""
    W, H = spec["size"]
    canvas = Image.new("RGB", (W, H), hex_to_rgb(spec["bg"]))
    for c in spec["cells"]:
        try:
            _render_cell(canvas, c, W, H)
        except Exception as exc:
            name = Path(c.get("path", "?")).name
            # Mensaje simple y serializable para que viaje bien desde el proceso hijo
            raise RenderError(f"{name}: {type(exc).__name__}: {exc}") from None
    out = Path(spec["out"])
    out.parent.mkdir(parents=True, exist_ok=True)
    dpi = (spec["dpi"], spec["dpi"])
    if spec["format"] == "png":
        _atomic_save(canvas, out, "PNG", dpi=dpi, optimize=False)
    else:
        q = int(spec["quality"])
        _atomic_save(canvas, out, "JPEG", quality=q, dpi=dpi, optimize=True,
                     subsampling=0 if q >= 90 else 2)
    return {"out": str(out), "size": [W, H]}
