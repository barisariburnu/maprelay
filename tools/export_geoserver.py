"""Create a portable GeoServer package from the configured source database."""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "server")]
import config
import psycopg

from geoserver.exporter import ExportRequest, available_layers, export_bundle


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--theme", default="midnight")
    parser.add_argument(
        "--bbox", nargs=4, type=float, required=True, metavar=("WEST", "SOUTH", "EAST", "NORTH")
    )
    parser.add_argument("--layers", nargs="+", help="Default: all available prepared layers")
    parser.add_argument("--output", type=Path, default=config.EXPORT_DIRECTORY)
    args = parser.parse_args()
    with psycopg.connect(config.conninfo()) as connection:
        layers = args.layers or available_layers(connection, config.OSM_SCHEMA)
    result = export_bundle(
        config.conninfo(),
        ExportRequest(args.theme, tuple(args.bbox), layers),
        args.output,
        config.THEMES_FILE,
        config.OSM_SCHEMA,
        print,
        config.EXPORT_MAX_FEATURES,
    )
    print(result["path"])


if __name__ == "__main__":
    main()
