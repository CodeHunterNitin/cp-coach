"""Loads config.yaml once and exposes typed accessors."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

BACKEND_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIST = Path(os.environ.get("FRONTEND_DIST", BACKEND_DIR.parent / "frontend" / "dist"))
DATA_DIR = Path(os.environ.get("CP_COACH_DATA_DIR", BACKEND_DIR / "data"))
CONFIG_PATH = Path(os.environ.get("CP_COACH_CONFIG", BACKEND_DIR / "config.yaml"))


@lru_cache(maxsize=1)
def get_config() -> dict[str, Any]:
    with open(CONFIG_PATH, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def normalize_db_url(url: str) -> str:
    """Hosted Postgres providers hand out postgres:// or postgresql:// URLs; SQLAlchemy needs the driver name."""
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


def database_url() -> str:
    """DATABASE_URL (e.g. a free Neon Postgres) > CP_COACH_DB_URL > local SQLite file."""
    override = os.environ.get("DATABASE_URL") or os.environ.get("CP_COACH_DB_URL")
    if override:
        return normalize_db_url(override.strip())
    path = Path(get_config()["database_path"])
    if not path.is_absolute():
        path = BACKEND_DIR / path
    return f"sqlite:///{path}"
