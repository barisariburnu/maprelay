"""Environment-only configuration shared by Docker services."""

import json
import os
import re
from pathlib import Path

from psycopg.conninfo import make_conninfo

ROOT = Path(__file__).resolve().parents[1]
DB_HOST = os.getenv("DB_HOST", "database")
DB_PORT = int(os.getenv("DB_PORT", "5432"))
DB_NAME = os.getenv("DB_NAME", "maprelay")
DB_USER = os.getenv("DB_USER", "maprelay")
DB_PASS = os.getenv("DB_PASSWORD", "")
OSM_SCHEMA = os.getenv("OSM_SCHEMA", "maprelay")
if not re.fullmatch(r"[a-z_][a-z0-9_]*", OSM_SCHEMA):
    raise ValueError("OSM_SCHEMA must be a lowercase SQL identifier.")
THEMES_FILE = Path(os.getenv("THEMES_FILE", str(ROOT / "styles/themes.json")))
EXPORT_DIRECTORY = Path(os.getenv("EXPORT_DIRECTORY", "/exports"))
CACHE_DIRECTORY = Path(os.getenv("CACHE_DIRECTORY", "/cache"))
PUBLIC_URL = os.getenv("PUBLIC_URL", "http://127.0.0.1:8099").rstrip("/")
DATA_BOUNDS = json.loads(os.getenv("DATA_BOUNDS", "[28.95,40.10,29.20,40.30]"))
ADMIN_ENABLED = os.getenv("ADMIN_ENABLED", "1").lower() not in ("0", "false")
EXPORT_ENABLED = os.getenv("EXPORT_ENABLED", "1").lower() not in ("0", "false")
EXPORT_MAX_FEATURES = int(os.getenv("EXPORT_MAX_FEATURES", "500000"))
QUERY_TIMEOUT_MS = int(os.getenv("QUERY_TIMEOUT_MS", "20000"))


def conninfo():
    return make_conninfo(host=DB_HOST, port=DB_PORT, dbname=DB_NAME, user=DB_USER, password=DB_PASS)
