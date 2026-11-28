"""Engine-level checks: EXIF orientation, stub guard, and an opt-in real model run."""

from __future__ import annotations

import importlib.util
import os
from pathlib import Path

import pytest
from PIL import Image

from app.core.config import get_settings
from app.core.face import (
    decode_image,
    extract_face_embedding,
    validate_engine_configuration,
)


def test_decode_image_applies_exif_orientation(tmp_path):
    source = Image.new("RGB", (40, 20), (200, 200, 200))
    exif = source.getexif()
    exif[274] = 6  # rotate 90 degrees clockwise when displayed
    path = tmp_path / "rotated.jpg"
    source.save(path, format="JPEG", exif=exif)

    decoded = decode_image(path.read_bytes())

    assert decoded.size == (20, 40)


def test_stub_engine_is_refused_outside_e2e(monkeypatch):
    monkeypatch.setenv("FACE_ENGINE", "stub")
    monkeypatch.delenv("E2E_TEST_MODE", raising=False)
    monkeypatch.setenv(
        "DATABASE_URL", "postgresql+psycopg://absensi:absensi@localhost/absensi"
    )
    get_settings.cache_clear()
    try:
        with pytest.raises(RuntimeError, match="stub"):
            validate_engine_configuration()
    finally:
        get_settings.cache_clear()


@pytest.mark.skipif(
    not os.getenv("FACE_TEST_IMAGE") or importlib.util.find_spec("cv2") is None,
    reason="FACE_TEST_IMAGE and OpenCV are required for the real model test",
)
def test_real_model_extracts_normalized_embedding(monkeypatch):
    monkeypatch.setenv("FACE_ENGINE", "sface")
    monkeypatch.setenv("FACE_MODEL_ROOT", os.getenv("FACE_MODEL_ROOT", "/models"))
    get_settings.cache_clear()
    try:
        extraction = extract_face_embedding(
            Path(os.environ["FACE_TEST_IMAGE"]).read_bytes()
        )
    finally:
        get_settings.cache_clear()

    assert len(extraction.embedding) == 128
    norm = sum(value * value for value in extraction.embedding) ** 0.5
    assert abs(norm - 1.0) < 1e-6
    assert extraction.quality["det_score"] > 0
    assert extraction.model_name == "sface"
