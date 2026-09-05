"""Bounded background exports for a trusted local operator interface."""

import json
import logging
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import config
import psycopg
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from geoserver.exporter import ExportRequest, available_layers, export_bundle

router = APIRouter(prefix="/exports", tags=["Portable GeoServer export"])
executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="export")
lock = threading.Lock()
jobs = {}
logger = logging.getLogger(__name__)


class RequestBody(BaseModel):
    theme: str
    bbox: tuple[float, float, float, float]
    layers: list[str]


def enabled():
    if not config.EXPORT_ENABLED:
        raise HTTPException(403, "Exports are disabled (EXPORT_ENABLED=0).")


@router.get("/options")
def options():
    enabled()
    try:
        with psycopg.connect(config.conninfo(), connect_timeout=5) as connection:
            layers = available_layers(connection, config.OSM_SCHEMA)
    except psycopg.Error:
        raise HTTPException(503, "Source database is unavailable.") from None
    themes = json.loads(config.THEMES_FILE.read_text(encoding="utf-8"))["themes"]
    return {
        "layers": layers,
        "themes": [key for key, value in themes.items() if value.get("template", "template") == "template"],
        "max_features": config.EXPORT_MAX_FEATURES,
        "bounds": config.DATA_BOUNDS,
    }


def run_job(job_id, request):
    def progress(message):
        with lock:
            jobs[job_id].update(status="running", message=message)

    try:
        result = export_bundle(
            config.conninfo(),
            request,
            config.EXPORT_DIRECTORY,
            config.THEMES_FILE,
            config.OSM_SCHEMA,
            progress,
            config.EXPORT_MAX_FEATURES,
        )
        with lock:
            jobs[job_id].update(
                status="completed",
                message="Package ready",
                path=result["path"],
                size_bytes=result["size_bytes"],
                manifest=result["manifest"],
                download_url=f"/exports/{job_id}/download",
            )
    except ValueError as error:
        with lock:
            jobs[job_id].update(status="failed", message=str(error))
    except Exception:
        logger.exception("Export failed: %s", job_id)
        with lock:
            jobs[job_id].update(
                status="failed", message="Export failed. Check source geometry and server logs."
            )


@router.post("", status_code=202)
def create(body: RequestBody):
    enabled()
    try:
        request = ExportRequest(body.theme, body.bbox, body.layers)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    themes = json.loads(config.THEMES_FILE.read_text(encoding="utf-8"))["themes"]
    if request.theme not in themes or themes[request.theme].get("template", "template") != "template":
        raise HTTPException(422, "Choose an available OSM vector theme.")
    with lock:
        if any(job["status"] in ("queued", "running") for job in jobs.values()):
            raise HTTPException(409, "An export is already running. Wait for it to finish.")
        # Completed ZIPs remain on disk for operator-managed retention, but job memory is bounded.
        while len(jobs) >= 20:
            jobs.pop(next(iter(jobs)))
        job_id = uuid.uuid4().hex
        jobs[job_id] = {"id": job_id, "status": "queued", "message": "Preparing snapshot"}
        executor.submit(run_job, job_id, request)
        return dict(jobs[job_id])


@router.get("/{job_id}")
def status(job_id: str):
    enabled()
    with lock:
        if job_id not in jobs:
            raise HTTPException(404, "Export job not found; jobs expire after restart or 20 newer jobs.")
        return {key: value for key, value in jobs[job_id].items() if key != "path"}


@router.get("/{job_id}/download")
def download(job_id: str):
    enabled()
    with lock:
        job = dict(jobs.get(job_id, {}))
    if job.get("status") != "completed":
        raise HTTPException(404, "Completed export not found.")
    return FileResponse(
        Path(job["path"]),
        filename="maprelay-" + job["manifest"]["theme"] + "-" + job_id[:8] + ".zip",
        media_type="application/zip",
    )
