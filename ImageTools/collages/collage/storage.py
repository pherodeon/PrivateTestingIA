"""Persistencia de proyectos en disco (``project.json`` con escritura atómica)."""
from __future__ import annotations

import copy
import json
import os
import shutil
import threading
import uuid
from datetime import datetime
from pathlib import Path

from .models import Settings

SCHEMA_VERSION = 1


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")


class ProjectStore:
    def __init__(self, data_dir: Path):
        self.root = Path(data_dir) / "projects"
        self.root.mkdir(parents=True, exist_ok=True)
        self._cache: dict[str, dict] = {}
        self._locks: dict[str, threading.RLock] = {}
        self._global = threading.Lock()

    # --- rutas ---------------------------------------------------------
    def dir(self, pid: str) -> Path:
        if not pid or "/" in pid or "\\" in pid or ".." in pid:
            raise KeyError(pid)
        return self.root / pid

    def cache_dir(self, pid: str) -> Path:
        return self.dir(pid) / "cache"

    def lock(self, pid: str) -> threading.RLock:
        with self._global:
            return self._locks.setdefault(pid, threading.RLock())

    # --- CRUD ----------------------------------------------------------
    def list(self) -> list[dict]:
        out = []
        for d in sorted(self.root.iterdir()):
            if (d / "project.json").exists():
                try:
                    p = self.get(d.name)
                except Exception:
                    continue
                cover = None
                for pg in p["pages"]:
                    from .layout import json_leaves

                    leaves = json_leaves(pg.get("tree"))
                    if leaves:
                        cover = leaves[0]
                        break
                if cover is None and p["photos"]:
                    cover = next(iter(p["photos"]))
                out.append({
                    "id": p["id"], "name": p["name"], "updated_at": p["updated_at"],
                    "n_photos": len(p["photos"]), "n_pages": len(p["pages"]), "cover": cover,
                })
        out.sort(key=lambda x: x["updated_at"], reverse=True)
        return out

    def create(self, name: str, source: dict, settings: dict | None = None) -> dict:
        pid = uuid.uuid4().hex[:12]
        d = self.dir(pid)
        (d / "uploads").mkdir(parents=True)
        (d / "cache").mkdir()
        (d / "export").mkdir()
        if source.get("type") == "upload":
            source = {**source, "path": str(d / "uploads")}
        project = {
            "schema_version": SCHEMA_VERSION,
            "id": pid,
            "name": name,
            "created_at": now(),
            "updated_at": now(),
            "rev": 0,
            "source": source,
            "settings": Settings(**(settings or {})).model_dump(),
            "photos": {},
            "pages": [],
            "tray": [],
            "generated": False,
        }
        self.save(project, bump=False)
        return project

    def get(self, pid: str) -> dict:
        with self.lock(pid):
            if pid in self._cache:
                return self._cache[pid]
            f = self.dir(pid) / "project.json"
            if not f.exists():
                raise KeyError(pid)
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                bak = f.with_suffix(".json.bak")
                data = json.loads(bak.read_text(encoding="utf-8"))
            self._cache[pid] = data
            return data

    def save(self, project: dict, bump: bool = True) -> dict:
        pid = project["id"]
        with self.lock(pid):
            if bump:
                project["rev"] = project.get("rev", 0) + 1
            project["updated_at"] = now()
            d = self.dir(pid)
            d.mkdir(parents=True, exist_ok=True)
            f = d / "project.json"
            tmp = d / f"project.json.{os.getpid()}.{threading.get_ident()}.tmp"
            tmp.write_text(json.dumps(project, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
            if f.exists():
                shutil.copy2(f, d / "project.json.bak")
            os.replace(tmp, f)
            self._cache[pid] = project
            return project

    def delete(self, pid: str) -> None:
        with self.lock(pid):
            shutil.rmtree(self.dir(pid), ignore_errors=True)
            self._cache.pop(pid, None)

    def duplicate(self, pid: str) -> dict:
        src = self.get(pid)
        new_id = uuid.uuid4().hex[:12]
        sd, nd = self.dir(pid), self.dir(new_id)
        shutil.copytree(sd, nd, ignore=shutil.ignore_patterns("export", "*.tmp"))
        (nd / "export").mkdir(exist_ok=True)
        p = copy.deepcopy(src)
        p["id"] = new_id
        p["name"] = f"{src['name']} (copia)"
        p["created_at"] = now()
        if p["source"].get("type") == "upload":
            old_up = str(sd / "uploads")
            p["source"]["path"] = str(nd / "uploads")
            for ph in p["photos"].values():
                if ph["path"].startswith(old_up):
                    ph["path"] = str(nd / "uploads") + ph["path"][len(old_up):]
        p["rev"] = 0
        return self.save(p, bump=False)
