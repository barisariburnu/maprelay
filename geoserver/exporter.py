"""Read a consistent PostGIS snapshot and create a self-contained GeoServer bundle."""

import hashlib
import json
import math
import os
import re
import shutil
import tempfile
import uuid
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import psycopg
import shapefile
from psycopg import sql
from psycopg.rows import dict_row

from .catalog import FIELDS, LAYERS, WEB_MERCATOR_WKT
from .sld import build_sld


@dataclass(frozen=True)
class ExportRequest:
    theme: str
    bbox: tuple[float, float, float, float]
    layers: list[str]

    def __post_init__(self):
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,30}", self.theme):
            raise ValueError("Invalid theme identifier.")
        if len(self.bbox) != 4 or not all(math.isfinite(v) for v in self.bbox):
            raise ValueError("Provide four finite WGS84 bounds: west, south, east, north.")
        w, s, e, n = self.bbox
        if not (-180 <= w < e <= 180 and -85.0511 <= s < n <= 85.0511):
            raise ValueError("Invalid bounds or unsupported antimeridian crossing.")
        if (
            not self.layers
            or len(set(self.layers)) != len(self.layers)
            or any(n not in LAYERS for n in self.layers)
        ):
            raise ValueError("Choose unique known export layers.")


def available_layers(connection, schema="maprelay"):
    return [
        name
        for name, spec in LAYERS.items()
        if connection.execute("SELECT to_regclass(%s)", (f"{schema}.{spec.table}",)).fetchone()[0]
    ]


def write_shapefile(directory: Path, layer: str, rows, max_features=500_000):
    """Write one UTF-8 Shapefile ZIP; never silently truncate records or text."""
    directory.mkdir(parents=True, exist_ok=True)
    base = directory / layer
    dimension = LAYERS[layer].dimension
    shape_type = {1: shapefile.MULTIPOINT, 2: shapefile.POLYLINE, 3: shapefile.POLYGON}[dimension]
    count = 0
    with shapefile.Writer(str(base), shapeType=shape_type, encoding="utf-8") as writer:
        writer.field("feature_id", "N", 18, 0)
        for field in FIELDS:
            if field in ("rank", "area"):
                writer.field(field, "N", 20, 4)
            else:
                writer.field(field, "C", 254)
        for row in rows:
            count += 1
            if count > max_features:
                raise ValueError("Export feature limit exceeded; select a smaller region.")
            values = []
            for field in FIELDS:
                value = row.get(field)
                if field in ("rank", "area") and value is not None:
                    if not math.isfinite(float(value)) or len(f"{float(value):.4f}") > 20:
                        raise ValueError(f"{layer}.{field} exceeds the Shapefile numeric field range.")
                if field not in ("rank", "area"):
                    value = "" if value is None else str(value).rstrip(" \x00")
                    if len(value.encode("utf-8")) > 254:
                        raise ValueError(
                            f"{layer}.{field} exceeds the Shapefile 254-byte text limit; export cannot preserve it."
                        )
                values.append(value)
            writer.shape(row["geometry"])
            writer.record(count, *values)
            if writer.shp.tell() > 1_800_000_000 or writer.dbf.tell() > 1_800_000_000:
                raise ValueError(
                    "Shapefile is approaching its 2 GB portability limit; select a smaller region."
                )
    base.with_suffix(".prj").write_text(WEB_MERCATOR_WKT, encoding="ascii")
    base.with_suffix(".cpg").write_text("UTF-8", encoding="ascii")
    archive = base.with_suffix(".zip")
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as output:
        for ext in (".shp", ".shx", ".dbf", ".prj", ".cpg"):
            output.write(base.with_suffix(ext), layer + ext)
    return {
        "path": str(archive),
        "feature_count": count,
        "sha256": file_sha256(archive),
    }


def file_sha256(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def feature_rows(connection, layer, bbox, schema):
    spec = LAYERS[layer]
    columns = {
        r[0]
        for r in connection.execute(
            "SELECT attname FROM pg_attribute WHERE attrelid=to_regclass(%s) AND attnum>0 AND NOT attisdropped",
            (f"{schema}.{spec.table}",),
        )
    }
    if "geom3857" not in columns:
        raise ValueError(f"Missing prepared geometry: {schema}.{spec.table}.geom3857")
    fields = sql.SQL(", ").join(
        sql.Identifier(f) if f in columns else sql.SQL("NULL AS {}").format(sql.Identifier(f)) for f in FIELDS
    )
    query = sql.SQL("""WITH bounds AS (SELECT ST_Transform(ST_MakeEnvelope(%s,%s,%s,%s,4326),3857) AS geom),
        clipped AS (SELECT {fields}, ST_Multi(ST_CollectionExtract(ST_Intersection(ST_MakeValid(t.geom3857),b.geom),{dim})) AS export_geom
          FROM {table} t CROSS JOIN bounds b
          WHERE t.geom3857 && b.geom)
        SELECT {fields}, ST_AsGeoJSON(export_geom)::json AS geometry FROM clipped
        WHERE export_geom IS NOT NULL AND NOT ST_IsEmpty(export_geom)""").format(
        fields=fields, dim=sql.Literal(spec.dimension), table=sql.Identifier(schema, spec.table)
    )
    with connection.cursor(name="export_" + uuid.uuid4().hex, row_factory=dict_row) as cursor:
        cursor.itersize = 1000
        cursor.execute(query, tuple(bbox))
        yield from cursor


def export_bundle(
    conninfo,
    request: ExportRequest,
    output_directory: Path,
    themes_file: Path,
    schema="maprelay",
    progress=None,
    max_features=500_000,
):
    if not re.fullmatch(r"[a-z_][a-z0-9_]*", schema):
        raise ValueError("Invalid source schema.")
    themes = json.loads(themes_file.read_text(encoding="utf-8"))["themes"]
    if request.theme not in themes:
        raise ValueError("Unknown theme.")
    theme = themes[request.theme]
    if theme.get("template", "template") != "template":
        raise ValueError("Satellite/external raster themes cannot be exported as standalone OSM WMS data.")
    colors = theme["colors"]
    output_directory.mkdir(parents=True, exist_ok=True)
    export_id = uuid.uuid4().hex
    manifest = {
        "format_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "theme": request.theme,
        "bbox_wgs84": request.bbox,
        "crs": "EPSG:3857",
        "encoding": "UTF-8",
        "background_color": colors.get("background", "#ffffff"),
        "attribution": "© OpenStreetMap contributors",
        "data_license": "https://www.openstreetmap.org/copyright",
        "layer_order": [],
        "layers": [],
        "warnings": [
            "SLD is a WMS-specific rendering profile; MapLibre zoom interpolation, label placement, casing and font metrics are not reproduced pixel-for-pixel.",
            "A regional snapshot; future source changes require a new export.",
            "Shapefile text is limited to 254 UTF-8 bytes. Oversized values fail the export instead of being silently truncated.",
            "Trailing spaces and null padding in text are normalized for DBF compatibility.",
        ],
    }
    with tempfile.TemporaryDirectory(prefix="building-", dir=output_directory) as work:
        work = Path(work)
        (work / "layers").mkdir()
        (work / "styles").mkdir()
        with psycopg.connect(conninfo, connect_timeout=10) as connection:
            connection.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            connection.execute("SET statement_timeout='300s'")
            available = available_layers(connection, schema)
            missing = set(request.layers) - set(available)
            if missing:
                raise ValueError("Prepared source layers are missing: " + ", ".join(sorted(missing)))
            total = 0
            for name in LAYERS:
                if name not in request.layers:
                    continue
                if progress:
                    progress("Exporting " + name)
                result = write_shapefile(
                    work / "layers",
                    name,
                    feature_rows(connection, name, request.bbox, schema),
                    max_features - total,
                )
                total += result["feature_count"]
                if not result["feature_count"]:
                    manifest["warnings"].append(
                        name + ": empty in the selected region; omitted from publication."
                    )
                    continue
                style_data = build_sld(name, colors)
                (work / "styles" / f"{name}.sld").write_bytes(style_data)
                manifest["layer_order"].append(name)
                manifest["layers"].append(
                    {
                        "name": name,
                        "file": f"layers/{name}.zip",
                        "style": f"styles/{name}.sld",
                        "source_table": f"{schema}.{LAYERS[name].table}",
                        "feature_count": result["feature_count"],
                        "sha256": result["sha256"],
                        "style_sha256": hashlib.sha256(style_data).hexdigest(),
                    }
                )
        if not manifest["layers"]:
            raise ValueError("No features intersect the selected region.")
        (work / "manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        (work / "palette.json").write_text(json.dumps(theme, ensure_ascii=False, indent=2), encoding="utf-8")
        shutil.copyfile(Path(__file__).with_name("publish.py"), work / "publish.py")
        shutil.copyfile(Path(__file__).with_name("PUBLISHING.md"), work / "PUBLISHING.md")
        shutil.copyfile(Path(__file__).resolve().parents[1] / "LICENSE", work / "LICENSE")
        (work / "Dockerfile").write_text(
            'FROM python:3.12-slim-bookworm\nWORKDIR /bundle\nCOPY publish.py /opt/publish.py\nCOPY LICENSE /opt/LICENSE\nUSER 10001:10001\nENTRYPOINT ["python", "/opt/publish.py", "--bundle", "/bundle"]\n',
            encoding="utf-8",
        )
        (work / ".dockerignore").write_text("**\n!publish.py\n!LICENSE\n", encoding="utf-8")
        (work / "compose.yml").write_text(
            'name: maprelay-publication\nservices:\n  publish:\n    build: .\n    volumes: ["./:/bundle:ro"]\n    stdin_open: true\n    tty: true\n',
            encoding="utf-8",
        )
        final = output_directory / (export_id + ".zip")
        temp = output_directory / (export_id + ".zip.part")
        try:
            with zipfile.ZipFile(temp, "w", zipfile.ZIP_DEFLATED) as bundle:
                for p in (
                    work / "manifest.json",
                    work / "palette.json",
                    work / "publish.py",
                    work / "PUBLISHING.md",
                    work / "LICENSE",
                    work / "Dockerfile",
                    work / "compose.yml",
                    work / ".dockerignore",
                ):
                    bundle.write(p, p.name)
                for layer in manifest["layers"]:
                    for field in ("file", "style"):
                        bundle.write(work / layer[field], layer[field])
            os.replace(temp, final)
        finally:
            if temp.exists():
                temp.unlink()
    return {"id": export_id, "path": str(final), "manifest": manifest, "size_bytes": final.stat().st_size}
