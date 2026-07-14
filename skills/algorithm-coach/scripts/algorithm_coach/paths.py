from __future__ import annotations

import os
import sys
from pathlib import Path


def skill_root() -> Path:
    return Path(__file__).resolve().parents[2]


def default_home() -> Path:
    override = os.environ.get("ALGORITHM_COACH_HOME")
    if override:
        return Path(override).expanduser().resolve()

    xdg_data_home = os.environ.get("XDG_DATA_HOME")
    if xdg_data_home:
        base = Path(xdg_data_home).expanduser()
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    elif os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    else:
        base = Path.home() / ".local" / "share"
    return (base / "algorithm-coach").resolve()


def default_catalog() -> Path:
    return skill_root() / "assets" / "problem-bank.json"
