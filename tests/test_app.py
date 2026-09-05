import json

import config
import entrypoint
import main
import themes
from fastapi.testclient import TestClient

client = TestClient(main.app)


def test_programmatic_styles_are_valid_json():
    for item in client.get("/themes").json()["themes"]:
        data = client.get("/styles/" + item["key"] + ".json").json()
        assert data["version"] == 8
        assert data["layers"][0]["id"] == "background"
        assert data["sources"]["osmvt"]["maxzoom"] == 16
        assert "{{" not in json.dumps(data)


def test_theme_state_survives_initialization(tmp_path, monkeypatch):
    path = tmp_path / "themes.json"
    monkeypatch.setattr(config, "THEMES_FILE", path)
    entrypoint.initialize_state()
    theme = themes.read()["themes"]["paper"]
    theme["name"] = 'Kurum "Gündüz"'
    assert client.put("/admin/theme/institution", json=theme).status_code == 200
    entrypoint.initialize_state()
    assert themes.read()["themes"]["institution"]["name"] == theme["name"]
    assert client.get("/styles/institution.json").json()["name"] == theme["name"]


def test_invalid_palette_does_not_modify_state(tmp_path, monkeypatch):
    path = tmp_path / "themes.json"
    monkeypatch.setattr(config, "THEMES_FILE", path)
    entrypoint.initialize_state()
    before = path.read_bytes()
    theme = themes.read()["themes"]["paper"]
    theme["colors"]["water"] = "red"
    assert client.put("/admin/theme/custom", json=theme).status_code == 422
    assert path.read_bytes() == before


def test_management_and_exports_can_be_disabled(monkeypatch):
    monkeypatch.setattr(config, "ADMIN_ENABLED", False)
    assert client.post("/admin/default/paper").status_code == 403
    monkeypatch.setattr(config, "EXPORT_ENABLED", False)
    assert client.get("/exports/options").status_code == 403


def test_invalid_export_and_unknown_download():
    response = client.post(
        "/exports", json={"theme": "midnight", "bbox": [29, 40, 28, 41], "layers": ["roads"]}
    )
    assert response.status_code == 422
    assert client.get("/exports/unknown/download").status_code == 404


def test_invalid_tile_coordinates():
    assert client.get("/tile/17/0/0.pbf").status_code == 404
    assert client.get("/tile/1/9/9.pbf").status_code == 404
