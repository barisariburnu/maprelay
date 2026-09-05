"""Publish an extracted portable bundle to an existing GeoServer. Python 3.10+, no packages."""

import argparse
import base64
import getpass
import hashlib
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path


def identifier(value, allow_leading_digit=False):
    pattern = r"[a-z0-9][a-z0-9_-]{0,62}" if allow_leading_digit else r"[a-z][a-z0-9_-]{0,62}"
    if not re.fullmatch(pattern, value):
        raise ValueError("Use a lowercase identifier starting with a letter (maximum 63 characters).")
    return value


def read_bundle(directory):
    directory = Path(directory).resolve()
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("format_version") != 1 or not manifest.get("layers"):
        raise ValueError("Unsupported or empty bundle.")
    identifier(manifest["theme"], allow_leading_digit=True)
    names = []
    for layer in manifest["layers"]:
        name = identifier(layer["name"])
        names.append(name)
        for field, expected in [("file", f"layers/{name}.zip"), ("style", f"styles/{name}.sld")]:
            path = (directory / layer[field]).resolve()
            if layer[field] != expected or not path.is_relative_to(directory) or not path.is_file():
                raise ValueError("Invalid bundle file path.")
        if hashlib.sha256((directory / layer["file"]).read_bytes()).hexdigest() != layer["sha256"]:
            raise ValueError("Checksum mismatch: " + name)
        if hashlib.sha256((directory / layer["style"]).read_bytes()).hexdigest() != layer["style_sha256"]:
            raise ValueError("Style checksum mismatch: " + name)
    if len(set(names)) != len(names) or names != manifest["layer_order"]:
        raise ValueError("Invalid layer order.")
    return manifest


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError(
            "GeoServer redirected the request. Use its final URL; credentials were not forwarded."
        )


class GeoServer:
    def __init__(self, url, username, password):
        parsed = urllib.parse.urlsplit(url)
        if (
            parsed.scheme not in ("http", "https")
            or not parsed.hostname
            or parsed.username
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("Provide the GeoServer base URL without credentials, query or fragment.")
        self.url = url.rstrip("/")
        self.auth = "Basic " + base64.b64encode(f"{username}:{password}".encode()).decode()
        self.opener = urllib.request.build_opener(NoRedirect())

    def request(self, method, path, body=None, content_type="application/json", missing_ok=False):
        if isinstance(body, dict):
            body = json.dumps(body).encode()
        request = urllib.request.Request(
            self.url + "/rest/" + path,
            data=body,
            method=method,
            headers={"Authorization": self.auth, "Content-Type": content_type, "Accept": "application/json"},
        )
        try:
            with self.opener.open(request, timeout=180) as response:
                return response.read()
        except urllib.error.HTTPError as error:
            if missing_ok and error.code == 404:
                return None
            raise RuntimeError(
                f"GeoServer {method} {path}: HTTP {error.code}. Check server logs and publication permissions."
            ) from None


def publish(directory, manifest, server, workspace):
    """Use a fresh workspace so partial imports never overwrite an existing publication."""
    workspace = identifier(workspace)
    base = "workspaces/" + workspace
    if server.request("GET", base + ".json", missing_ok=True) is not None:
        raise ValueError(
            "Workspace already exists. Choose a new workspace for this snapshot; existing publications are never overwritten."
        )
    server.request("POST", "workspaces", {"workspace": {"name": workspace}})
    for layer in manifest["layers"]:
        name = layer["name"]
        print("Publishing " + name, flush=True)
        server.request(
            "PUT",
            f"{base}/datastores/{name}/file.shp?configure=all&charset=UTF-8",
            (directory / layer["file"]).read_bytes(),
            "application/zip",
        )
        server.request(
            "POST",
            f"{base}/styles?name={name}",
            (directory / layer["style"]).read_bytes(),
            "application/vnd.ogc.sld+xml",
        )
        server.request(
            "PUT",
            f"layers/{workspace}:{name}",
            {
                "layer": {
                    "defaultStyle": {"name": name, "workspace": workspace},
                    "attribution": {
                        "title": "© OpenStreetMap contributors",
                        "href": "https://www.openstreetmap.org/copyright",
                    },
                }
            },
        )
    west, south, east, north = manifest["bbox_wgs84"]
    group = {
        "layerGroup": {
            "name": manifest["theme"],
            "mode": "SINGLE",
            "title": "OSM " + manifest["theme"],
            "abstractTxt": "Regional OSM snapshot. © OpenStreetMap contributors. " + manifest["created_at"],
            "publishables": {
                "published": [
                    {"@type": "layer", "name": workspace + ":" + name} for name in manifest["layer_order"]
                ]
            },
            "styles": {"style": [{"name": name, "workspace": workspace} for name in manifest["layer_order"]]},
            "bounds": {"minx": west, "miny": south, "maxx": east, "maxy": north, "crs": "EPSG:4326"},
        }
    }
    server.request("POST", base + "/layergroups", group)
    params = {
        "service": "WMS",
        "version": "1.1.1",
        "request": "GetMap",
        "layers": workspace + ":" + manifest["theme"],
        "styles": "",
        "srs": "EPSG:4326",
        "bbox": ",".join(map(str, manifest["bbox_wgs84"])),
        "width": 1200,
        "height": 900,
        "format": "image/png",
        "bgcolor": "0x" + manifest["background_color"].lstrip("#"),
    }
    return {
        "capabilities": server.url + "/" + workspace + "/wms?service=WMS&request=GetCapabilities",
        "preview": server.url + "/wms?" + urllib.parse.urlencode(params),
        "layer": workspace + ":" + manifest["theme"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--url", required=True, help="Example: https://maps.institution.example/geoserver")
    parser.add_argument("--workspace", required=True, help="New dedicated workspace for this snapshot")
    parser.add_argument("--username", default="admin")
    parser.add_argument(
        "--dry-run", action="store_true", help="Validate files and show plan without connecting"
    )
    args = parser.parse_args()
    try:
        manifest = read_bundle(args.bundle)
        identifier(args.workspace)
        print(
            f"Bundle: {manifest['theme']}; {len(manifest['layers'])} layers; target workspace: {args.workspace}"
        )
        if args.dry_run:
            print("Layer order: " + ", ".join(manifest["layer_order"]))
            return 0
        password = os.environ.get("GEOSERVER_PASSWORD") or getpass.getpass("GeoServer password: ")
        result = publish(args.bundle, manifest, GeoServer(args.url, args.username, password), args.workspace)
        print(json.dumps(result, indent=2))
        return 0
    except (ValueError, RuntimeError, OSError, KeyError) as error:
        print("Publication failed: " + str(error))
        print("If an upload was interrupted, inspect the new workspace before retrying with another name.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
