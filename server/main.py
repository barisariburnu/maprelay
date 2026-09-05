"""MapRelay HTTP application: map preview, theme studio, and portable export."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config
import export_api
import psycopg
import themes
import tiles
from fastapi import FastAPI, HTTPException, Response
from fastapi.staticfiles import StaticFiles

app = FastAPI(title="MapRelay", version="1.0.0")
app.include_router(export_api.router)


@app.get("/health")
def health():
    try:
        with psycopg.connect(config.conninfo(), connect_timeout=3) as connection:
            connection.execute("SELECT 1")
        return {"database": "enabled", "application": "MapRelay"}
    except psycopg.Error:
        return {"database": "unavailable", "application": "MapRelay"}


@app.get("/themes")
def theme_list():
    data = themes.read()
    return {
        "default": data["default"],
        "themes": [
            {"key": key, **{k: v for k, v in value.items() if k != "colors"}}
            for key, value in data["themes"].items()
        ],
    }


@app.get("/styles/{key}.json")
def style(key: str):
    data = themes.read()["themes"]
    if key not in data:
        raise HTTPException(404, "Theme not found.")
    return themes.style(data[key])


@app.get("/admin/data")
def admin_data():
    return {**themes.read(), "writable": config.ADMIN_ENABLED}


def edit(function, *args):
    if not config.ADMIN_ENABLED:
        raise HTTPException(403, "Theme editing is disabled.")
    try:
        return function(*args)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error


@app.put("/admin/theme/{key}")
def save_theme(key: str, body: dict):
    return edit(themes.save, key, body)


@app.delete("/admin/theme/{key}")
def delete_theme(key: str):
    return edit(themes.delete, key)


@app.post("/admin/default/{key}")
def default_theme(key: str):
    return edit(themes.change_default, key)


@app.get("/tile/{z}/{x}/{y}.pbf")
def tile(z: int, x: int, y: int):
    try:
        data, source = tiles.render(z, x, y)
    except ValueError as error:
        raise HTTPException(404, str(error)) from error
    except psycopg.Error:
        raise HTTPException(503, "Source database is unavailable or an import is running.") from None
    return Response(
        data,
        media_type="application/vnd.mapbox-vector-tile",
        headers={"X-Tile-Source": source, "Cache-Control": "public,max-age=3600"},
    )


app.mount("/", StaticFiles(directory=config.ROOT / "web", html=True), name="web")
