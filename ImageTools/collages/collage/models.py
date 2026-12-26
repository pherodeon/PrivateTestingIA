"""Modelos de configuración y utilidades de unidades."""
from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator

UNIT_TO_MM = {"mm": 1.0, "cm": 10.0, "in": 25.4}

# Formatos predefinidos en mm (ancho x alto en vertical)
PRESETS = {
    "A3": (297, 420),
    "A4": (210, 297),
    "A5": (148, 210),
    "Carta": (215.9, 279.4),
    "10x15": (100, 150),
    "13x18": (130, 180),
    "15x20": (150, 200),
    "20x30": (200, 300),
    "Cuadrado 20x20": (200, 200),
    "Cuadrado 30x30": (300, 300),
}


class ExportSettings(BaseModel):
    format: Literal["jpg", "png"] = "jpg"
    quality: int = Field(92, ge=60, le=100)
    dest: Literal["zip", "folder", "both"] = "zip"
    folder: str | None = None  # None -> <proyecto>/export


class Settings(BaseModel):
    page_w: float = Field(210, gt=0)
    page_h: float = Field(297, gt=0)
    unit: Literal["mm", "cm", "in", "px"] = "mm"
    dpi: int = Field(300, ge=36, le=1200)
    n_per_page: int = Field(6, ge=1, le=12)
    spacing: float = Field(3, ge=0)
    margin: float = Field(5, ge=0)
    bg_color: str = "#ffffff"
    respect_reading_order: bool = False
    export: ExportSettings = Field(default_factory=ExportSettings)

    @field_validator("bg_color")
    @classmethod
    def _hex(cls, v: str) -> str:
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", v):
            raise ValueError("bg_color debe ser #RRGGBB")
        return v.lower()

    # --- conversiones -------------------------------------------------
    def to_mm(self, value: float) -> float:
        if self.unit == "px":
            return value * 25.4 / self.dpi
        return value * UNIT_TO_MM[self.unit]

    def page_mm(self) -> tuple[float, float]:
        return self.to_mm(self.page_w), self.to_mm(self.page_h)

    def page_px(self) -> tuple[int, int]:
        if self.unit == "px":
            return int(round(self.page_w)), int(round(self.page_h))
        w, h = self.page_mm()
        return int(round(w / 25.4 * self.dpi)), int(round(h / 25.4 * self.dpi))


def parse_page_ranges(spec: str, total: int) -> list[int]:
    """'1-10, 15' -> índices base 0. Cadena vacía -> todas."""
    spec = (spec or "").strip()
    if not spec or spec.lower() in ("all", "todas"):
        return list(range(total))
    out: list[int] = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            a, b = int(a), int(b)
            if a > b:
                a, b = b, a
            out.extend(range(a, b + 1))
        else:
            out.append(int(part))
    res = []
    for p in out:
        if 1 <= p <= total and (p - 1) not in res:
            res.append(p - 1)
    return res
