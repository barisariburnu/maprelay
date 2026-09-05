"""Load one regional PBF with the MapRelay flex schema. Run with the tools service."""

import argparse
import os
import subprocess
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parents[1] / "server")]
import config
import psycopg
from psycopg import sql

from geoserver.catalog import LAYERS


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pbf", type=Path)
    parser.add_argument(
        "--replace",
        action="store_true",
        help="Replace this schema after stopping the app and backing up the database",
    )
    args = parser.parse_args()
    if not args.pbf.is_file():
        parser.error("PBF file does not exist.")
    with psycopg.connect(config.conninfo()) as connection:
        exists = connection.execute(
            "SELECT EXISTS(SELECT 1 FROM information_schema.tables WHERE table_schema=%s)",
            (config.OSM_SCHEMA,),
        ).fetchone()[0]
        if exists and not args.replace:
            parser.error("Data already exists. Use a new schema or explicitly pass --replace.")
        connection.execute("CREATE EXTENSION IF NOT EXISTS postgis")
        connection.execute(
            sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(sql.Identifier(config.OSM_SCHEMA))
        )
    command = [
        "osm2pgsql",
        "--create",
        "--slim",
        "--drop",
        "--output=flex",
        "--style=/app/pipeline/osm.lua",
        "--middle-schema=" + config.OSM_SCHEMA,
        "--database=" + config.DB_NAME,
        "--username=" + config.DB_USER,
        "--host=" + config.DB_HOST,
        "--port=" + str(config.DB_PORT),
        "--cache=256",
        "--number-processes=2",
        str(args.pbf),
    ]
    subprocess.run(command, check=True, env=dict(os.environ, PGPASSWORD=config.DB_PASS))
    with psycopg.connect(config.conninfo()) as connection:
        for name in LAYERS:
            table = sql.Identifier(config.OSM_SCHEMA, name)
            connection.execute(sql.SQL("ANALYZE {}").format(table))
            count = connection.execute(sql.SQL("SELECT count(*) FROM {}").format(table)).fetchone()[0]
            print(f"{name}: {count:,} features", flush=True)
    for path in config.CACHE_DIRECTORY.rglob("*.pbf"):
        path.unlink()
    print("Import complete. Start or restart the app. Previous portable exports remain unchanged.")


if __name__ == "__main__":
    main()
