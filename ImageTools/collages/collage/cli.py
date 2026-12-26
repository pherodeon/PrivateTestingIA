"""Línea de comandos: ``collage serve``."""
from __future__ import annotations

import argparse
import socket

import uvicorn

from .api import create_app
from .config import load_config


def _lan_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))
            return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"


def main(argv=None):
    ap = argparse.ArgumentParser(prog="collage", description="Aplicación web de collages")
    sub = ap.add_subparsers(dest="cmd")
    sv = sub.add_parser("serve", help="Arranca el servidor web")
    sv.add_argument("--config", help="Ruta a settings.toml")
    sv.add_argument("--host")
    sv.add_argument("--port", type=int)
    sv.add_argument("--data-dir")
    args = ap.parse_args(argv)
    if args.cmd != "serve":
        ap.print_help()
        return
    cfg = load_config(args.config)
    if args.host:
        cfg.host = args.host
    if args.port:
        cfg.port = args.port
    if args.data_dir:
        from pathlib import Path

        cfg.data_dir = Path(args.data_dir).resolve()
        cfg.data_dir.mkdir(parents=True, exist_ok=True)
    app = create_app(cfg)
    print(f"\n  Collage en marcha:  http://localhost:{cfg.port}   ·   LAN: http://{_lan_ip()}:{cfg.port}")
    print(f"  Datos en: {cfg.data_dir}\n")
    uvicorn.run(app, host=cfg.host, port=cfg.port, log_level="warning")


if __name__ == "__main__":
    main()
