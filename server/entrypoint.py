"""Bootstrap the persistent theme file without replacing operator edits."""

import os
import shutil

import config


def initialize_state():
    config.THEMES_FILE.parent.mkdir(parents=True, exist_ok=True)
    if not config.THEMES_FILE.exists():
        shutil.copyfile(config.ROOT / "styles/themes.json", config.THEMES_FILE)


if __name__ == "__main__":
    initialize_state()
    os.execvp(
        "python",
        [
            "python",
            "-m",
            "uvicorn",
            "main:app",
            "--app-dir",
            "/app/server",
            "--host",
            "0.0.0.0",
            "--port",
            "8099",
        ],
    )
