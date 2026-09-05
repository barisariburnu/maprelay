"""Opt-in live verification against the dedicated local test GeoServer."""

import argparse
import io
import json
import os
import sys
import time
import urllib.request
import uuid
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "server")]
import config
import psycopg
from PIL import Image

from geoserver.exporter import ExportRequest, available_layers, export_bundle
from geoserver.publish import GeoServer, publish, read_bundle


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8089/geoserver")
    args = parser.parse_args()
    with psycopg.connect(config.conninfo()) as connection:
        layers = available_layers(connection, config.OSM_SCHEMA)
    result = export_bundle(
        config.conninfo(),
        ExportRequest("midnight", tuple(config.DATA_BOUNDS), layers),
        config.EXPORT_DIRECTORY,
        config.THEMES_FILE,
        config.OSM_SCHEMA,
        print,
    )
    report_dir = ROOT / "test-results"
    report_dir.mkdir(exist_ok=True)
    folder = report_dir / ("bundle-" + result["id"])
    folder.mkdir()
    with zipfile.ZipFile(result["path"]) as archive:
        archive.extractall(folder)
    manifest = read_bundle(folder)
    server = GeoServer(args.url, "admin", os.environ["GEOSERVER_PASSWORD"])
    workspace = "qa_" + uuid.uuid4().hex[:10]
    started = time.monotonic()
    publication = publish(folder, manifest, server, workspace)
    with urllib.request.urlopen(publication["capabilities"]) as response:
        capabilities = response.read()
        ET.fromstring(capabilities)
        assert manifest["theme"].encode() in capabilities
    with urllib.request.urlopen(publication["preview"]) as response:
        png = response.read()
    image = Image.open(io.BytesIO(png))
    image.load()
    assert image.format == "PNG" and len(image.convert("RGB").getcolors(image.width * image.height)) > 10, (
        "WMS image must contain rendered features"
    )
    (report_dir / "wms-preview.png").write_bytes(png)
    report = {
        "export": result["path"],
        "publication": publication,
        "workspace": workspace,
        "layers": manifest["layers"],
        "wms_image_size": image.size,
        "publication_seconds": round(time.monotonic() - started, 2),
    }
    (report_dir / "publication.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
