"""Configuración de la aplicación (settings.toml + variables de entorno)."""
from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class AppConfig:
    host: str = "0.0.0.0"
    port: int = 8000
    data_dir: Path = field(default_factory=lambda: Path.home() / ".collage")
    allowed_roots: list[Path] = field(default_factory=lambda: [Path.home()])
    workers: int = max(1, (os.cpu_count() or 2))
    layout_weights: dict = field(default_factory=lambda: {"w1": 1.0, "w2": 0.3, "w3": 0.05, "k": 3.0})

    def is_allowed(self, path: Path) -> bool:
        try:
            p = path.resolve()
        except OSError:
            return False
        for root in self.allowed_roots:
            r = root.resolve()
            if p == r or r in p.parents:
                return True
        return False


def load_config(path: str | os.PathLike | None = None) -> AppConfig:
    """Carga la configuración. Prioridad: env > archivo > valores por defecto."""
    cfg = AppConfig()
    candidates = [path] if path else [os.environ.get("COLLAGE_CONFIG"), "settings.toml"]
    for c in candidates:
        if c and Path(c).is_file():
            with open(c, "rb") as fh:
                data = tomllib.load(fh)
            srv = data.get("server", {})
            cfg.host = srv.get("host", cfg.host)
            cfg.port = int(srv.get("port", cfg.port))
            cfg.workers = int(srv.get("workers", cfg.workers))
            st = data.get("storage", {})
            if "data_dir" in st:
                cfg.data_dir = Path(os.path.expanduser(st["data_dir"])).resolve()
            if "allowed_roots" in st:
                cfg.allowed_roots = [Path(os.path.expanduser(r)) for r in st["allowed_roots"]]
            lay = data.get("layout", {})
            cfg.layout_weights.update({k: float(v) for k, v in lay.items()})
            break
    if os.environ.get("COLLAGE_DATA_DIR"):
        cfg.data_dir = Path(os.environ["COLLAGE_DATA_DIR"]).resolve()
    if os.environ.get("COLLAGE_ALLOWED_ROOTS"):
        cfg.allowed_roots = [Path(p) for p in os.environ["COLLAGE_ALLOWED_ROOTS"].split(os.pathsep) if p]
    if os.environ.get("COLLAGE_PORT"):
        cfg.port = int(os.environ["COLLAGE_PORT"])
    cfg.data_dir.mkdir(parents=True, exist_ok=True)
    return cfg
