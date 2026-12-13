"""Release and database-schema version information.

``/api/v1/version`` is intentionally public so operators and the frontend can
verify which build talks to which database revision without a login. It never
returns secrets: only the release version, build metadata, and Alembic state.
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db import get_db
from app.version import VERSION as SOURCE_VERSION

APP_NAME = "absensi-sekolah"
API_VERSION = "v1"
ALEMBIC_DIR = Path(__file__).resolve().parents[2] / "alembic"

router = APIRouter(prefix="/api/v1", tags=["system"])


def app_version() -> str:
    """Prefer the image build argument, fall back to the generated source."""

    return os.getenv("APP_VERSION") or SOURCE_VERSION


@lru_cache(maxsize=1)
def latest_migration() -> str | None:
    """Return the Alembic head shipped with this build."""

    if not ALEMBIC_DIR.is_dir():
        return None
    config = Config()
    config.set_main_option("script_location", str(ALEMBIC_DIR))
    try:
        return ScriptDirectory.from_config(config).get_current_head()
    except Exception:
        return None


def database_revision(db: Session) -> str | None:
    """Return ``alembic_version.version_num`` or ``None`` when unavailable."""

    try:
        return db.execute(
            text("SELECT version_num FROM alembic_version")
        ).scalar_one_or_none()
    except Exception:
        return None


@router.get("/version")
def version(db: Session = Depends(get_db)) -> dict[str, Any]:
    head = latest_migration()
    revision = database_revision(db)
    if revision is None or head is None:
        up_to_date: bool | None = None
    else:
        up_to_date = revision == head
    return {
        "name": APP_NAME,
        "version": app_version(),
        "api_version": API_VERSION,
        "git_sha": os.getenv("GIT_SHA", ""),
        "build_date": os.getenv("BUILD_DATE", ""),
        "database": {
            "revision": revision,
            "latest": head,
            "up_to_date": up_to_date,
        },
    }
