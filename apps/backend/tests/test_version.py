import re
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app
from app.version import VERSION


def test_version_is_semver():
    assert re.fullmatch(r"\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?", VERSION)


def test_version_file_matches_generated_source():
    root_version = Path(__file__).resolve().parents[3] / "VERSION"
    if not root_version.is_file():
        # The backend image only copies apps/backend; CI runs from the repo root.
        return
    assert root_version.read_text(encoding="utf-8").strip() == VERSION


def test_version_endpoint_reports_build_and_schema():
    response = TestClient(app).get("/api/v1/version")

    assert response.status_code == 200
    payload = response.json()
    assert payload["name"] == "absensi-sekolah"
    assert payload["version"] == VERSION
    assert payload["api_version"] == "v1"
    assert set(payload["database"]) == {"revision", "latest", "up_to_date"}
    assert payload["database"]["latest"] == "0018_report_paper_settings"
    assert payload["database"]["up_to_date"] in (True, False, None)


def test_health_exposes_version():
    payload = TestClient(app).get("/health").json()

    assert payload["status"] == "ok"
    assert payload["version"] == VERSION
