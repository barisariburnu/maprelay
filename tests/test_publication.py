import hashlib
import json
import tempfile
from pathlib import Path
from unittest.mock import Mock

import pytest

from geoserver.exporter import write_shapefile
from geoserver.publish import publish, read_bundle


def test_existing_workspace_is_never_changed():
    server = Mock()
    server.request.return_value = b'{"workspace":{}}'
    with pytest.raises(ValueError, match="already exists"):
        publish(Path("."), {}, server, "existing")
    server.request.assert_called_once_with("GET", "workspaces/existing.json", missing_ok=True)


def test_corrupt_or_traversing_bundle_is_rejected():
    with tempfile.TemporaryDirectory() as directory:
        directory = Path(directory)
        (directory / "layers").mkdir()
        (directory / "styles").mkdir()
        (directory / "layers/roads.zip").write_bytes(b"data")
        (directory / "styles/roads.sld").write_bytes(b"style")
        layer = {
            "name": "roads",
            "file": "layers/roads.zip",
            "style": "styles/roads.sld",
            "sha256": hashlib.sha256(b"data").hexdigest(),
            "style_sha256": hashlib.sha256(b"style").hexdigest(),
        }
        manifest = {"format_version": 1, "theme": "night", "layers": [layer], "layer_order": ["roads"]}

        def save():
            (directory / "manifest.json").write_text(json.dumps(manifest))

        save()
        assert read_bundle(directory)["layer_order"] == ["roads"]
        (directory / "layers/roads.zip").write_bytes(b"corrupt")
        with pytest.raises(ValueError, match="Checksum"):
            read_bundle(directory)
        layer["file"] = "../roads.zip"
        save()
        with pytest.raises(ValueError, match="path"):
            read_bundle(directory)


def test_export_rejects_oversized_utf8_without_truncation():
    row = {"name": "İ" * 128, "geometry": {"type": "MultiLineString", "coordinates": [[[1, 2], [3, 4]]]}}
    with tempfile.TemporaryDirectory() as directory, pytest.raises(ValueError, match="254-byte"):
        write_shapefile(Path(directory), "roads", [row])


def test_total_feature_limit_is_enforced():
    row = {"name": "road", "geometry": {"type": "MultiLineString", "coordinates": [[[1, 2], [3, 4]]]}}
    with tempfile.TemporaryDirectory() as directory, pytest.raises(ValueError, match="limit"):
        write_shapefile(Path(directory), "roads", [row, row], max_features=1)
