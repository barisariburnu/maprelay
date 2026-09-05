"""Validated palette persistence and programmatic MapLibre style generation."""

import json
import os
import re
import tempfile
import threading
from pathlib import Path

import config

from geoserver.catalog import LAYERS

LOCK = threading.RLock()
DEFAULTS = json.loads((config.ROOT / "styles/themes.json").read_text(encoding="utf-8"))
COLOR_KEYS = set(DEFAULTS["themes"]["midnight"]["colors"])


def read():
    return json.loads(config.THEMES_FILE.read_text(encoding="utf-8"))


def write(data):
    config.THEMES_FILE.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", dir=config.THEMES_FILE.parent, delete=False
    ) as file:
        json.dump(data, file, ensure_ascii=False, indent=2)
        temporary = Path(file.name)
    os.replace(temporary, config.THEMES_FILE)


def validate(key, theme):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,30}", key):
        raise ValueError("Use 2–31 lowercase letters, digits or hyphens.")
    if not isinstance(theme.get("name"), str) or not theme["name"].strip():
        raise ValueError("A display name is required.")
    colors = theme.get("colors", {})
    if not isinstance(colors, dict) or set(colors) != COLOR_KEYS:
        raise ValueError("The palette must contain every supported color key exactly once.")
    if not all(
        isinstance(color, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", color) for color in colors.values()
    ):
        raise ValueError("Colors must use #RRGGBB notation.")
    accent = theme.get("accent", "#5cceb3")
    if not isinstance(accent, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", accent):
        raise ValueError("Invalid accent color.")
    return {
        "name": theme["name"].strip(),
        "dark": bool(theme.get("dark", True)),
        "accent": accent,
        "colors": colors,
    }


def save(key, theme):
    cleaned = validate(key, theme)
    with LOCK:
        data = read()
        data["themes"][key] = cleaned
        write(data)
    return {"key": key, "warnings": []}


def change_default(key):
    with LOCK:
        data = read()
        if key not in data["themes"]:
            raise ValueError("Theme not found.")
        data["default"] = key
        write(data)
    return {"default": key}


def delete(key):
    with LOCK:
        data = read()
        if key not in data["themes"]:
            raise ValueError("Theme not found.")
        if key == data["default"]:
            raise ValueError("Choose another default theme before deleting this one.")
        del data["themes"][key]
        write(data)
    return {"key": key}


def style(theme):
    c = theme["colors"]
    layers = [{"id": "background", "type": "background", "paint": {"background-color": c["background"]}}]
    for name, spec in LAYERS.items():
        base = {"id": name, "source": "osmvt", "source-layer": name, "minzoom": spec.min_zoom}
        if spec.dimension == 3:
            color = c.get(name, c["landcover_green"])
            if name == "landcover":
                color = ["match", ["get", "category"]]
                for category in (
                    "forest",
                    "green",
                    "agriculture",
                    "industrial",
                    "military",
                    "residential",
                    "bare",
                    "wetland",
                ):
                    color.extend([category, c["landcover_" + category]])
                color.append(c["landcover_green"])
            layers.append({**base, "type": "fill", "paint": {"fill-color": color, "fill-opacity": 0.85}})
        elif spec.dimension == 2:
            color = c.get(name, c["roads_street"])
            width = ["interpolate", ["linear"], ["zoom"], 6, 0.5, 16, 2.8]
            if name == "roads":
                color = ["match", ["get", "category"]]
                for category in ("motorway", "trunk", "primary", "secondary", "street", "service"):
                    color.extend([category, c["roads_" + category]])
                color.append(c["roads_service"])
            layers.append({**base, "type": "line", "paint": {"line-color": color, "line-width": width}})
        else:
            layers.append(
                {
                    **base,
                    "type": "symbol",
                    "layout": {
                        "text-field": ["get", "name"],
                        "text-font": ["Noto Sans Regular"],
                        "text-size": 12,
                        "text-max-width": 9,
                    },
                    "paint": {
                        "text-color": c["label_poi" if name == "poi" else "label_city"],
                        "text-halo-color": c["halo"],
                        "text-halo-width": 1.2,
                    },
                }
            )
    return {
        "version": 8,
        "name": theme["name"],
        "glyphs": config.PUBLIC_URL + "/fonts/{fontstack}/{range}.pbf",
        "sources": {
            "osmvt": {
                "type": "vector",
                "tiles": [config.PUBLIC_URL + "/tile/{z}/{x}/{y}.pbf"],
                "minzoom": 0,
                "maxzoom": 16,
                "attribution": "© OpenStreetMap contributors",
            }
        },
        "layers": layers,
    }
