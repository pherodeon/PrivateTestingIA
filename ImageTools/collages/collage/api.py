"""API REST (FastAPI) y servidor de la interfaz estática."""
from __future__ import annotations

import asyncio
import copy
import json
import os
import shutil
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ValidationError

from . import __version__, engine, imaging
from .config import AppConfig, load_config
from .jobs import JobManager
from .models import PRESETS, Settings
from .storage import ProjectStore

STATIC_DIR = Path(__file__).parent / "static"


# ---------------------------------------------------------------- esquemas

class SourceIn(BaseModel):
    type: str = "folder"  # folder | upload
    path: str | None = None
    recursive: bool = False


class ProjectIn(BaseModel):
    name: str
    source: SourceIn
    settings: dict | None = None


class ProjectPatch(BaseModel):
    name: str | None = None
    settings: dict | None = None


class OpsIn(BaseModel):
    rev: int
    ops: list[dict[str, Any]]


class GenerateIn(BaseModel):
    scope: str = "all"  # all | unedited
    rev: int | None = None


class PreviewIn(BaseModel):
    settings: dict


class ExportIn(BaseModel):
    pages: str = ""
    format: str | None = None
    quality: int | None = None
    dest: str | None = None
    folder: str | None = None


# ---------------------------------------------------------------- serialización

def serialize_page(project: dict, pg: dict) -> dict:
    return {**pg, "cells": engine.page_cells(project, pg), "photo_ids": engine.page_pids(pg)}


def serialize_project(project: dict) -> dict:
    out = {k: v for k, v in project.items() if k != "pages"}
    out["pages"] = [serialize_page(project, pg) for pg in project["pages"]]
    st = Settings(**project["settings"])
    out["page_px"] = st.page_px()
    out["page_mm"] = st.page_mm()
    return out


def refresh_missing(project: dict) -> bool:
    changed = False
    for ph in project["photos"].values():
        if ph.get("status") == "error":
            continue
        status = "ok" if os.path.exists(ph["path"]) else "missing"
        if ph.get("status") != status:
            ph["status"] = status
            changed = True
    return changed


# ---------------------------------------------------------------- app

def create_app(cfg: AppConfig | None = None) -> FastAPI:
    cfg = cfg or load_config()
    store = ProjectStore(cfg.data_dir)
    jobs = JobManager(store, cfg.workers, cfg.layout_weights)
    weights = cfg.layout_weights

    @asynccontextmanager
    async def lifespan(app):
        yield
        jobs.shutdown()

    app = FastAPI(title="Collage", version=__version__, lifespan=lifespan)
    app.state.cfg, app.state.store, app.state.jobs = cfg, store, jobs

    def get_project(pid: str) -> dict:
        try:
            return store.get(pid)
        except KeyError:
            raise HTTPException(404, "Proyecto no encontrado")

    # ------------------------------------------------------------ info
    @app.get("/api/info")
    def info():
        return {"version": __version__, "heif": imaging.HEIF, "formats": sorted(imaging.SUPPORTED),
                "presets": PRESETS, "defaults": Settings().model_dump(),
                "allowed_roots": [str(r) for r in cfg.allowed_roots]}

    # ------------------------------------------------------------ proyectos
    @app.get("/api/projects")
    def list_projects():
        return store.list()

    @app.post("/api/projects", status_code=201)
    def create_project(body: ProjectIn):
        src = body.source.model_dump()
        if src["type"] == "folder":
            if not src.get("path"):
                raise HTTPException(422, "Falta la ruta de la carpeta")
            p = Path(os.path.expanduser(src["path"]))
            if not p.is_dir():
                raise HTTPException(422, f"No existe la carpeta: {p}")
            if not cfg.is_allowed(p):
                raise HTTPException(403, "La carpeta no está dentro de las raíces permitidas")
            src["path"] = str(p.resolve())
        elif src["type"] != "upload":
            raise HTTPException(422, "Tipo de origen no válido")
        try:
            project = store.create(body.name.strip() or "Proyecto", src, body.settings)
        except ValidationError as exc:
            raise HTTPException(422, str(exc))
        return serialize_project(project)

    @app.get("/api/projects/{pid}")
    def read_project(pid: str):
        with store.lock(pid):
            project = get_project(pid)
            if refresh_missing(project):
                store.save(project, bump=False)
            return serialize_project(project)

    @app.patch("/api/projects/{pid}")
    def patch_project(pid: str, body: ProjectPatch):
        with store.lock(pid):
            project = copy.deepcopy(get_project(pid))
            if body.name is not None:
                project["name"] = body.name.strip() or project["name"]
            if body.settings is not None:
                try:
                    merged = {**project["settings"], **body.settings}
                    if "export" in body.settings:
                        merged["export"] = {**project["settings"]["export"], **body.settings["export"]}
                    project["settings"] = Settings(**merged).model_dump()
                except ValidationError as exc:
                    raise HTTPException(422, exc.errors()[0]["msg"])
            store.save(project)
            return serialize_project(project)

    @app.delete("/api/projects/{pid}", status_code=204)
    def delete_project(pid: str):
        get_project(pid)
        store.delete(pid)

    @app.post("/api/projects/{pid}/duplicate", status_code=201)
    def duplicate_project(pid: str):
        get_project(pid)
        return serialize_project(store.duplicate(pid))

    # ------------------------------------------------------------ sistema de archivos
    @app.get("/api/fs/browse")
    def browse(path: str = ""):
        if not path:
            return {"path": "", "parent": None,
                    "dirs": [{"name": str(r), "path": str(r.resolve())} for r in cfg.allowed_roots if r.exists()],
                    "images": 0}
        p = Path(os.path.expanduser(path))
        if not p.is_dir() or not cfg.is_allowed(p):
            raise HTTPException(403, "Ruta no permitida")
        dirs, images = [], 0
        try:
            for e in sorted(p.iterdir(), key=lambda e: e.name.lower()):
                if e.name.startswith("."):
                    continue
                if e.is_dir():
                    dirs.append({"name": e.name, "path": str(e.resolve())})
                elif imaging.is_supported(e):
                    images += 1
        except PermissionError:
            raise HTTPException(403, "Sin permiso de lectura")
        parent = str(p.resolve().parent)
        is_root = any(p.resolve() == r.resolve() for r in cfg.allowed_roots)
        return {"path": str(p.resolve()), "parent": "" if is_root else parent, "dirs": dirs, "images": images}

    # ------------------------------------------------------------ importar
    @app.post("/api/projects/{pid}/import")
    def import_photos(pid: str, recursive: bool | None = None):
        get_project(pid)
        job = jobs.start_import(pid, recursive)
        return {"job_id": job.id}

    @app.post("/api/projects/{pid}/upload")
    async def upload(pid: str, files: list[UploadFile] = File(...)):
        project = get_project(pid)
        if project["source"]["type"] != "upload":
            raise HTTPException(409, "Este proyecto importa desde una carpeta")
        dest = store.dir(pid) / "uploads"
        dest.mkdir(exist_ok=True)
        saved = []
        for f in files:
            name = Path(f.filename or "foto").name
            if not imaging.is_supported(name):
                continue
            target = dest / name
            stem, suf, k = target.stem, target.suffix, 1
            while target.exists():
                target = dest / f"{stem}_{k}{suf}"
                k += 1
            with open(target, "wb") as out:
                shutil.copyfileobj(f.file, out)
            saved.append(target.name)
        return {"saved": saved}

    # ------------------------------------------------------------ imágenes
    def _photo_img(pid: str, photo: str, kind: str, rot: int):
        project = get_project(pid)
        ph = project["photos"].get(photo)
        if not ph or not ph.get("sha1"):
            raise HTTPException(404)
        path = imaging.cached_image(store.cache_dir(pid), ph["sha1"], kind, rot)
        if not path:
            raise HTTPException(404)
        return FileResponse(path, media_type="image/webp",
                            headers={"Cache-Control": "public, max-age=31536000, immutable"})

    @app.get("/api/photos/{pid}/{photo}/thumb")
    def thumb(pid: str, photo: str, rot: int = 0):
        return _photo_img(pid, photo, "thumb", rot)

    @app.get("/api/photos/{pid}/{photo}/preview")
    def preview(pid: str, photo: str, rot: int = 0):
        return _photo_img(pid, photo, "preview", rot)

    @app.get("/api/photos/{pid}/{photo}/original")
    def original(pid: str, photo: str):
        project = get_project(pid)
        ph = project["photos"].get(photo)
        if not ph or not os.path.exists(ph["path"]):
            raise HTTPException(404)
        return FileResponse(ph["path"])

    # ------------------------------------------------------------ generación y edición
    @app.post("/api/projects/{pid}/generate")
    def generate(pid: str, body: GenerateIn):
        with store.lock(pid):
            project = copy.deepcopy(get_project(pid))
            if body.rev is not None and body.rev != project["rev"]:
                raise HTTPException(409, "El proyecto ha cambiado; recarga")
            engine.generate(project, body.scope, weights)
            project["generated"] = True
            store.save(project)
            return serialize_project(project)

    @app.post("/api/projects/{pid}/preview-layout")
    def preview_layout(pid: str, body: PreviewIn):
        project = copy.deepcopy(get_project(pid))
        try:
            project["settings"] = Settings(**{**project["settings"], **body.settings}).model_dump()
        except ValidationError as exc:
            raise HTTPException(422, exc.errors()[0]["msg"])
        st = Settings(**project["settings"])
        usable = [p for p, ph in project["photos"].items() if ph.get("status") != "error"]
        pids = engine.sort_pids(project, usable)[: st.n_per_page]
        pg = engine.new_page(st.n_per_page)
        engine.layout_page(project, pg, pids, weights)
        return {"page": serialize_page(project, pg), "page_px": st.page_px(), "page_mm": st.page_mm()}

    @app.post("/api/projects/{pid}/ops")
    def ops(pid: str, body: OpsIn):
        with store.lock(pid):
            current = get_project(pid)
            if body.rev != current["rev"]:
                raise HTTPException(409, "El proyecto ha cambiado; recarga")
            project = copy.deepcopy(current)
            rot_before = {k: v.get("rotation_user", 0) for k, v in project["photos"].items()}
            touched: set[str] = set()
            try:
                for op in body.ops:
                    touched |= engine.apply_op(project, op, weights)
            except (engine.OpError, KeyError, TypeError, ValueError) as exc:
                raise HTTPException(422, str(exc))
            store.save(project)
            rotations = {k: v.get("rotation_user", 0) for k, v in project["photos"].items()
                         if v.get("rotation_user", 0) != rot_before.get(k)}
            return {
                "rev": project["rev"],
                "page_order": [p["id"] for p in project["pages"]],
                "pages": [serialize_page(project, p) for p in project["pages"] if p["id"] in touched],
                "tray": project["tray"],
                "rotations": rotations,
            }

    @app.post("/api/projects/{pid}/pages/{page_id}/alternatives")
    def alternatives(pid: str, page_id: str):
        project = get_project(pid)
        try:
            _, pg = engine.find_page(project, page_id)
        except engine.OpError as exc:
            raise HTTPException(404, str(exc))
        return engine.alternatives(project, pg, weights)

    # ------------------------------------------------------------ exportar y trabajos
    @app.post("/api/projects/{pid}/export")
    def export(pid: str, body: ExportIn):
        get_project(pid)
        if body.format and body.format not in ("jpg", "png"):
            raise HTTPException(422, "Formato no válido")
        if body.dest and body.dest not in ("zip", "folder", "both"):
            raise HTTPException(422, "Destino no válido")
        job = jobs.start_export(pid, body.pages, body.format, body.quality, body.dest, body.folder, cfg.is_allowed)
        return {"job_id": job.id}

    def _job(job_id: str):
        try:
            return jobs.get(job_id)
        except KeyError:
            raise HTTPException(404, "Trabajo no encontrado")

    @app.get("/api/jobs/{job_id}")
    def job_status(job_id: str):
        return _job(job_id).public()

    @app.get("/api/jobs/{job_id}/events")
    async def job_events(job_id: str, request: Request):
        job = _job(job_id)

        async def stream():
            last = -1
            while True:
                if await request.is_disconnected():
                    break
                if job.version != last:
                    last = job.version
                    yield f"data: {json.dumps(job.public(), ensure_ascii=False)}\n\n"
                if job.status != "running":
                    break
                await asyncio.sleep(0.25)

        return StreamingResponse(stream(), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    @app.delete("/api/jobs/{job_id}", status_code=204)
    def cancel_job(job_id: str):
        _job(job_id)
        jobs.cancel(job_id)

    @app.get("/api/jobs/{job_id}/download")
    def download(job_id: str):
        job = _job(job_id)
        z = job.result.get("zip")
        if not z or not os.path.exists(z):
            raise HTTPException(404, "No hay ZIP disponible")
        return FileResponse(z, media_type="application/zip", filename=job.result.get("zip_name", "collage.zip"))

    # ------------------------------------------------------------ errores y estáticos
    @app.exception_handler(KeyError)
    async def _keyerror(request, exc):
        return JSONResponse({"detail": "No encontrado"}, status_code=404)

    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
    return app
