"""Regional indexed PostGIS-to-MVT queries with expiring filesystem cache."""

import hashlib
import os
import tempfile
import time
from pathlib import Path

import config
import psycopg
from psycopg import sql

from geoserver.catalog import LAYERS
from geoserver.exporter import available_layers


def render(z, x, y):
    if not 0 <= z <= 16 or not 0 <= x < 2**z or not 0 <= y < 2**z:
        raise ValueError("Tile coordinates outside the supported range.")
    namespace = hashlib.sha256(
        (config.DB_HOST + config.DB_NAME + config.OSM_SCHEMA + Path(__file__).read_text()).encode()
    ).hexdigest()[:12]
    target = config.CACHE_DIRECTORY / namespace / str(z) / str(x) / f"{y}.pbf"
    if target.exists() and time.time() - target.stat().st_mtime < 3600:
        return target.read_bytes(), "hit"
    tiles = []
    with psycopg.connect(config.conninfo(), connect_timeout=5) as connection:
        connection.execute(
            "SELECT set_config(%s,%s,true)", ("statement_timeout", str(config.QUERY_TIMEOUT_MS))
        )
        available = available_layers(connection, config.OSM_SCHEMA)
        for name, spec in LAYERS.items():
            if name not in available or z < spec.min_zoom:
                continue
            condition = sql.SQL("true")
            if name == "roads" and z < 12:
                condition = sql.SQL("category IN ('motorway','trunk','primary','secondary')")
            if name == "places" and z < 11:
                condition = sql.SQL("rank <= 2")
            query = sql.SQL("""WITH bounds AS (SELECT ST_TileEnvelope(%s,%s,%s) AS exact,ST_TileEnvelope(%s,%s,%s,margin=>0.015625) AS expanded)
              SELECT ST_AsMVT(features,%s,4096,'geometry') FROM
                (SELECT name,kind,category,ref,rank, ST_AsMVTGeom(ST_Simplify(geom3857,%s),bounds.exact,4096,64,true) AS geometry
                 FROM {table} CROSS JOIN bounds WHERE geom3857 && bounds.expanded AND {condition}) features
              WHERE geometry IS NOT NULL""").format(
                table=sql.Identifier(config.OSM_SCHEMA, spec.table), condition=condition
            )
            row = connection.execute(query, (z, x, y, z, x, y, name, 40075016.69 / 2**z / 4096)).fetchone()
            if row and row[0]:
                tiles.append(bytes(row[0]))
    result = b"".join(tiles)
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as file:
        file.write(result)
        temp = file.name
    os.replace(temp, target)
    return result, "generated"
