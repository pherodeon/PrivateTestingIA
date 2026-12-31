import os
import tomllib
from pathlib import Path

from senti.domain import Target

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    with open(ROOT / "config" / f"{name}.toml", "rb") as f:
        return tomllib.load(f)


def targets():
    return [Target(**t) for t in load("targets")["target"]]


def db_path():
    return Path(os.getenv("SENTI_DB") or load("scoring")["paths"]["db"])
