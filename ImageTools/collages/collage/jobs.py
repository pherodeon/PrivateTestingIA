"""Trabajos en segundo plano (importar y exportar) con progreso y cancelación."""
from __future__ import annotations

import multiprocessing
import os
import shutil
import tempfile
import threading
import time
import uuid
import zipfile
from concurrent.futures import Future, ProcessPoolExecutor, as_completed
from concurrent.futures.process import BrokenProcessPool
from pathlib import Path

from . import engine, imaging
from .models import Settings, parse_page_ranges
from .storage import ProjectStore


class Cancelled(Exception):
    pass


class Job:
    def __init__(self, kind: str, project_id: str):
        self.id = uuid.uuid4().hex[:12]
        self.kind = kind
        self.project_id = project_id
        self.status = "running"  # running | done | error | cancelled
        self.done = 0
        self.total = 0
        self.message = ""
        self.result: dict = {}
        self.cancel_flag = threading.Event()
        self.futures: list[Future] = []
        self.version = 0
        self.created = time.time()

    def update(self, **kw):
        for k, v in kw.items():
            setattr(self, k, v)
        self.version += 1

    def public(self) -> dict:
        return {"id": self.id, "kind": self.kind, "project_id": self.project_id, "status": self.status,
                "done": self.done, "total": self.total, "message": self.message, "result": self.result}


class JobManager:
    def __init__(self, store: ProjectStore, workers: int, weights: dict | None = None):
        self.store = store
        self.workers = workers
        self.weights = weights
        self._pool: ProcessPoolExecutor | None = None
        self.jobs: dict[str, Job] = {}
        self.tmp_root = Path(tempfile.mkdtemp(prefix="collage-jobs-"))

    @property
    def pool(self) -> ProcessPoolExecutor:
        if self._pool is None:
            # 'spawn' en todas las plataformas: mismo comportamiento que en Windows/macOS
            # y sin riesgos de fork() en un proceso con hilos.
            self._pool = ProcessPoolExecutor(max_workers=self.workers,
                                             mp_context=multiprocessing.get_context("spawn"))
        return self._pool

    def shutdown(self):
        if self._pool:
            self._pool.shutdown(cancel_futures=True)
        shutil.rmtree(self.tmp_root, ignore_errors=True)

    def get(self, job_id: str) -> Job:
        return self.jobs[job_id]

    def cancel(self, job_id: str):
        job = self.jobs[job_id]
        job.cancel_flag.set()
        for f in job.futures:
            f.cancel()

    def _start(self, job: Job, target, *args):
        self.jobs[job.id] = job

        def run():
            try:
                target(job, *args)
                if job.status == "running":
                    job.update(status="done")
            except Cancelled:
                job.update(status="cancelled", message="Cancelado")
            except Exception as exc:  # pragma: no cover - errores inesperados
                job.update(status="error", message=f"{type(exc).__name__}: {exc}")

        threading.Thread(target=run, daemon=True).start()
        return job

    # ------------------------------------------------------------ importar
    def start_import(self, project_id: str, recursive: bool | None = None) -> Job:
        return self._start(Job("import", project_id), self._do_import, recursive)

    def _do_import(self, job: Job, recursive: bool | None):
        project = self.store.get(job.project_id)
        src = project["source"]
        folder = Path(src["path"])
        rec = src.get("recursive", False) if recursive is None else recursive
        if not folder.is_dir():
            raise FileNotFoundError(f"No existe la carpeta {folder}")
        known = {p["path"] for p in project["photos"].values()}
        files = [str(f) for f in imaging.scan_folder(folder, rec) if str(f) not in known]
        job.update(total=len(files), message=f"Importando {len(files)} fotos")
        cache = str(self.store.cache_dir(job.project_id))
        metas = []
        futures = {self.pool.submit(imaging.process_photo, f, cache): f for f in files}
        job.futures = list(futures)
        for fut in as_completed(futures):
            if job.cancel_flag.is_set():
                raise Cancelled()
            try:
                metas.append(fut.result())
            except Exception as exc:  # proceso caído: la foto se marca como ilegible
                if isinstance(exc, BrokenProcessPool):
                    self._reset_pool()
                p = Path(futures[fut])
                metas.append({"path": str(p), "filename": p.name, "status": "error",
                              "error": f"{type(exc).__name__}: {exc}", "width": 1, "height": 1})
            job.update(done=job.done + 1)
        if job.cancel_flag.is_set():
            raise Cancelled()
        summary = self._merge_photos(job.project_id, metas)
        job.update(result=summary, message="Importación terminada")

    def _merge_photos(self, project_id: str, metas: list[dict]) -> dict:
        with self.store.lock(project_id):
            project = self.store.get(project_id)
            by_sha = {}
            for pid, p in project["photos"].items():
                by_sha.setdefault(p.get("sha1"), pid)
            added, errors, no_exif, dups = [], [], [], []
            for m in sorted(metas, key=lambda m: m["path"]):
                sha = m.get("sha1") or os.urandom(8).hex()
                pid = sha[:16]
                if pid in project["photos"]:
                    k = 2
                    while f"{pid}-{k}" in project["photos"]:
                        k += 1
                    pid = f"{pid}-{k}"
                photo = {
                    "id": pid, "path": m["path"], "filename": m["filename"], "sha1": m.get("sha1"),
                    "taken_at": m.get("taken_at"), "taken_at_source": m.get("taken_at_source"),
                    "width": m.get("width", 1), "height": m.get("height", 1),
                    "rotation_user": 0, "status": m.get("status", "ok"),
                }
                if m.get("sha1") in by_sha and m.get("sha1"):
                    photo["duplicate_of"] = by_sha[m["sha1"]]
                    dups.append({"filename": m["filename"], "duplicate_of": project["photos"][by_sha[m["sha1"]]]["filename"]})
                else:
                    by_sha[m.get("sha1")] = pid
                if photo["status"] == "error":
                    photo["error"] = m.get("error")
                    errors.append({"filename": m["filename"], "error": m.get("error")})
                elif photo["taken_at_source"] == "mtime":
                    no_exif.append(m["filename"])
                project["photos"][pid] = photo
                if photo["status"] != "error":
                    added.append(pid)
            engine.tray_insert(project, added)
            self.store.save(project)
        return {"added": len(added), "errors": errors, "no_exif": no_exif, "duplicates": dups}

    # ------------------------------------------------------------ exportar
    def start_export(self, project_id: str, pages: str, fmt: str | None, quality: int | None,
                     dest: str | None, folder: str | None, allowed) -> Job:
        return self._start(Job("export", project_id), self._do_export, pages, fmt, quality, dest, folder, allowed)

    def _do_export(self, job: Job, pages_spec, fmt, quality, dest, folder, allowed):
        project = self.store.get(job.project_id)
        st = Settings(**project["settings"])
        fmt = fmt or st.export.format
        quality = quality or st.export.quality
        dest = dest or st.export.dest
        folder = folder or st.export.folder
        idxs = parse_page_ranges(pages_spec, len(project["pages"]))
        W, H = st.page_px()
        name = safe_name(project["name"])
        if dest in ("folder", "both"):
            out_dir = Path(folder).expanduser() if folder else self.store.dir(job.project_id) / "export"
            if folder and not allowed(out_dir):
                raise PermissionError(f"La carpeta {out_dir} no está dentro de las raíces permitidas")
        else:
            out_dir = self.tmp_root / job.id
        out_dir.mkdir(parents=True, exist_ok=True)
        specs, skipped = [], []
        for i in idxs:
            try:
                spec = self._page_spec(project, i, st, out_dir, name, fmt, quality, (W, H))
            except _SkipPage as exc:
                skipped.append({"page": i + 1, "reason": str(exc)})
                continue
            except Exception as exc:  # la preparación de una página nunca detiene la exportación
                skipped.append({"page": i + 1, "reason": f"error al preparar la página: {exc}"})
                continue
            specs.append((i, spec))
        job.update(total=len(specs), message=f"Exportando {len(specs)} páginas")
        files = []
        try:
            futures = {self.pool.submit(imaging.render_page, s): i for i, s in specs}
        except BrokenProcessPool:
            self._reset_pool()
            futures = {self.pool.submit(imaging.render_page, s): i for i, s in specs}
        job.futures = list(futures)
        for fut in as_completed(futures):
            if job.cancel_flag.is_set():
                raise Cancelled()
            page_no = futures[fut] + 1
            try:
                files.append(fut.result()["out"])
            except BrokenProcessPool:
                # Un proceso de render murió (p. ej. sin memoria): se recrea el pool para
                # los siguientes trabajos y la página queda anotada como omitida.
                self._reset_pool()
                skipped.append({"page": page_no, "reason": "el proceso de render se detuvo inesperadamente"})
            except Exception as exc:
                skipped.append({"page": page_no, "reason": str(exc) or type(exc).__name__})
            job.update(done=job.done + 1)
        files.sort()
        skipped.sort(key=lambda s: s["page"])
        result = {"files": [Path(f).name for f in files], "skipped": skipped, "size_px": [W, H],
                  "folder": str(out_dir) if dest in ("folder", "both") else None}
        if dest in ("zip", "both") and files:
            zpath = self.tmp_root / f"{job.id}.zip"
            with zipfile.ZipFile(zpath, "w", zipfile.ZIP_STORED) as zf:
                for f in files:
                    zf.write(f, Path(f).name)
            result["zip"] = str(zpath)
            result["zip_name"] = f"{name}.zip"
            if dest == "zip":
                shutil.rmtree(out_dir, ignore_errors=True)
        msg = "Exportación terminada"
        if skipped:
            msg += f" con {len(skipped)} página(s) omitida(s)"
        job.update(result=result, message=msg)

    def _page_spec(self, project, i, st, out_dir, name, fmt, quality, size) -> dict:
        pg = project["pages"][i]
        cells = engine.page_cells(project, pg)
        if not cells:
            raise _SkipPage("página vacía")
        missing = [project["photos"][c["photo_id"]]["filename"] for c in cells
                   if not os.path.exists(project["photos"][c["photo_id"]]["path"])]
        if missing:
            raise _SkipPage(f"{len(missing)} foto(s) no encontradas: {', '.join(missing[:3])}")
        spec_cells = []
        for c in cells:
            ph = project["photos"][c["photo_id"]]
            spec_cells.append({"path": ph["path"], "rot": ph.get("rotation_user", 0), "rect": c["rect"],
                               "crop": c["crop"], "width": ph["width"], "height": ph["height"]})
        ext = "jpg" if fmt == "jpg" else "png"
        return {"size": size, "bg": st.bg_color, "cells": spec_cells,
                "out": str(out_dir / f"{name}_{i + 1:03d}.{ext}"),
                "format": fmt, "quality": quality, "dpi": st.dpi}

    def _reset_pool(self):
        pool, self._pool = self._pool, None
        if pool:
            pool.shutdown(wait=False, cancel_futures=True)


class _SkipPage(Exception):
    pass


def safe_name(name: str) -> str:
    keep = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in name.strip())
    return keep.strip("_") or "collage"
