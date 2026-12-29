from __future__ import annotations

import os
import sys
from pathlib import Path


APP_NAME = "WriteProof"


def get_app_data_dir() -> Path:
    if os.name == "nt":
        base_dir = os.environ.get("APPDATA")
        root = Path(base_dir) if base_dir else Path.home() / "AppData" / "Roaming"
    elif sys.platform == "darwin":
        root = Path.home() / "Library" / "Application Support"
    else:
        root = Path(
            os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")
        )
    app_dir = root / APP_NAME
    app_dir.mkdir(parents=True, exist_ok=True)
    return app_dir


def get_bundle_dir() -> Path:
    frozen_root = getattr(sys, "_MEIPASS", None)
    if frozen_root:
        return Path(frozen_root)
    return Path(__file__).resolve().parent.parent

