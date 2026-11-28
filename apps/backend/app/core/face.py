"""OpenCV SFace/YuNet integration: decoding, quality gates, embeddings, and bulk faces.

The models are loaded lazily (and warmed up at startup) so the first request
does not pay the initialization cost. Inference is CPU-bound and runs inside
FastAPI's threadpool because the attendance routes are synchronous.

Only normalized embeddings are persisted, never face photos.
"""

from __future__ import annotations

import hashlib
import io
import logging
import math
import threading
import warnings
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from PIL import Image, ImageOps
from sqlalchemy.engine import make_url

from app.core.config import Settings, get_settings
from app.core.vector import EMBEDDING_DIM

logger = logging.getLogger(__name__)

MAX_IMAGE_PIXELS = 20_000_000
ALLOWED_IMAGE_FORMATS = {"JPEG", "PNG", "WEBP"}

ENGINE_SFACE = "sface"
ENGINE_STUB = "stub"

DETECTOR_MODEL = "face_detection_yunet_2023mar.onnx"
RECOGNIZER_MODEL = "face_recognition_sface_2021dec.onnx"

_STATUS_DISABLED = "disabled"
_STATUS_READY = "ready"
_STATUS_UNAVAILABLE = "unavailable"
_STATUS_NOT_LOADED = "not_loaded"

_ENGINE_LOCK = threading.Lock()
_ENGINE: tuple[Any, Any] | None = None
_INFERENCE_SEMAPHORE: threading.BoundedSemaphore | None = None
_ENGINE_STATUS = _STATUS_NOT_LOADED


class FaceValidationError(Exception):
    """Client-correctable face/upload problem mapped to HTTP 422 by the app."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


class FaceEngineUnavailable(Exception):
    """The recognition engine is not configured or failed to load (HTTP 503)."""

    def __init__(self, message: str | None = None):
        super().__init__(
            message or "Layanan pengenalan wajah belum siap. Hubungi administrator."
        )
        self.message = str(self)


@dataclass
class FaceExtraction:
    """One detected face.

    ``embedding`` is empty and ``error_code`` is set when a bulk face fails a
    quality gate. Single-face callers receive an exception instead so the API
    can keep its existing 422 contract.
    """

    embedding: list[float] | None
    model_name: str
    quality: dict[str, Any]
    error_code: str | None = None
    error_message: str | None = None


def validate_engine_configuration(settings: Settings | None = None) -> None:
    """Fail fast when the stub engine is configured outside the E2E stack."""

    settings = settings or get_settings()
    if settings.face_engine not in {ENGINE_SFACE, ENGINE_STUB}:
        raise RuntimeError(
            "FACE_ENGINE harus 'sface' atau 'stub', " f"bukan {settings.face_engine!r}"
        )
    if settings.face_engine != ENGINE_STUB:
        return
    database = make_url(settings.database_url).database or ""
    if not settings.e2e_test_mode or not database.endswith("_e2e"):
        raise RuntimeError(
            "FACE_ENGINE=stub hanya diizinkan pada stack E2E "
            "(E2E_TEST_MODE=1 dan database *_e2e)."
        )


def decode_image(image_bytes: bytes) -> Image.Image:
    """Decode and orient an uploaded photo (EXIF-aware), rejecting unsafe files."""

    if not image_bytes:
        raise FaceValidationError(
            "FACE_IMAGE_INVALID", "File foto wajah kosong atau tidak valid."
        )
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(image_bytes)) as image:
                if image.format not in ALLOWED_IMAGE_FORMATS:
                    raise FaceValidationError(
                        "FACE_IMAGE_INVALID",
                        "Format foto wajah harus JPEG, PNG, atau WebP.",
                    )
                if image.width * image.height > MAX_IMAGE_PIXELS:
                    raise FaceValidationError(
                        "FACE_IMAGE_TOO_LARGE",
                        "Resolusi foto wajah terlalu besar.",
                    )
                image.load()
                return ImageOps.exif_transpose(image).convert("RGB")
    except FaceValidationError:
        raise
    except (
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
        OSError,
        SyntaxError,
        ValueError,
    ) as exc:
        raise FaceValidationError(
            "FACE_IMAGE_INVALID",
            "File bukan gambar yang valid atau tidak dapat diproses.",
        ) from exc


def _to_bgr(image: Image.Image):
    import numpy as np

    array = np.asarray(image, dtype=np.uint8)
    return array[:, :, ::-1].copy()


def _normalize(values: list[float]) -> list[float]:
    norm = math.sqrt(sum(float(value) * float(value) for value in values))
    if norm == 0:
        raise FaceValidationError(
            "FACE_INVALID_EMBEDDING",
            "Hasil ekstraksi wajah tidak valid. Coba lagi.",
        )
    return [float(value) / norm for value in values]


def _stub_embedding(image_bytes: bytes) -> list[float]:
    """Deterministic embedding for E2E tests; never used in production."""

    digest = hashlib.sha256(image_bytes).digest()
    values = [
        digest[index % len(digest)] / 255.0 - 0.5 for index in range(EMBEDDING_DIM)
    ]
    return _normalize(values)


def _inference_semaphore() -> threading.BoundedSemaphore:
    global _INFERENCE_SEMAPHORE
    if _INFERENCE_SEMAPHORE is None:
        with _ENGINE_LOCK:
            if _INFERENCE_SEMAPHORE is None:
                _INFERENCE_SEMAPHORE = threading.BoundedSemaphore(
                    max(1, get_settings().face_inference_concurrency)
                )
    return _INFERENCE_SEMAPHORE


def _model_paths(settings: Settings) -> tuple[Path, Path]:
    root = Path(settings.face_model_root)
    # The directory is the engine name, independent of a stale FACE_MODEL_NAME
    # inherited from the InsightFace deployment.
    if settings.face_engine == ENGINE_SFACE:
        base = root / ENGINE_SFACE
    else:
        base = root / settings.face_model_name
    return base / DETECTOR_MODEL, base / RECOGNIZER_MODEL


@lru_cache(maxsize=1)
def get_sface_models():
    """Load YuNet + SFace once per process."""

    settings = get_settings()
    detector_path, recognizer_path = _model_paths(settings)
    missing = [path for path in (detector_path, recognizer_path) if not path.is_file()]
    if missing:
        raise FaceEngineUnavailable(
            "Model pengenalan wajah belum tersedia. "
            f"Jalankan unduhan model (kurang: {', '.join(p.name for p in missing)})."
        )

    import cv2

    if settings.face_ort_intra_op_threads > 0:
        cv2.setNumThreads(settings.face_ort_intra_op_threads)

    detector = cv2.FaceDetectorYN.create(
        str(detector_path),
        "",
        (320, 320),
        score_threshold=settings.face_min_det_score,
        nms_threshold=0.3,
        top_k=5000,
    )
    recognizer = cv2.FaceRecognizerSF.create(str(recognizer_path), "")
    return detector, recognizer


def _scale_row(row, factor: float):
    import numpy as np

    scaled = np.asarray(row, dtype=np.float32).copy()
    scaled[0:4] *= factor
    scaled[4:14] *= factor
    return scaled


def _detect_rows(detector, bgr, det_size: int):
    """Run YuNet at an input size capped by ``det_size`` and map back."""

    import cv2
    import numpy as np

    height, width = bgr.shape[:2]
    scale = min(1.0, float(det_size) / max(height, width, 1))
    if scale < 1.0:
        work = cv2.resize(
            bgr,
            (max(1, int(width * scale)), max(1, int(height * scale))),
            interpolation=cv2.INTER_AREA,
        )
    else:
        work = bgr
    detector.setInputSize((work.shape[1], work.shape[0]))
    _, faces = detector.detect(work)
    if faces is None:
        return []
    rows = [np.asarray(row, dtype=np.float32) for row in faces]
    if scale < 1.0:
        rows = [_scale_row(row, 1.0 / scale) for row in rows]
    return rows


def _map_rotated_point(
    x_value: float, y_value: float, width: int, height: int, turns: int
):
    if turns == 1:  # 90 deg counter-clockwise
        return width - 1.0 - y_value, x_value
    if turns == 2:
        return width - 1.0 - x_value, height - 1.0 - y_value
    return y_value, height - 1.0 - x_value  # turns == 3


def _map_row_from_rotated(row, width: int, height: int, turns: int):
    import numpy as np

    mapped = np.asarray(row, dtype=np.float32).copy()
    x, y, w, h = (float(value) for value in row[:4])
    corners = [
        _map_rotated_point(x, y, width, height, turns),
        _map_rotated_point(x + w, y, width, height, turns),
        _map_rotated_point(x, y + h, width, height, turns),
        _map_rotated_point(x + w, y + h, width, height, turns),
    ]
    xs = [point[0] for point in corners]
    ys = [point[1] for point in corners]
    mapped[0:4] = [min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)]
    for index in range(5):
        px, py = _map_rotated_point(
            float(row[4 + index * 2]),
            float(row[5 + index * 2]),
            width,
            height,
            turns,
        )
        mapped[4 + index * 2] = px
        mapped[5 + index * 2] = py
    return mapped


def _detect_faces_with_fallback(detector, bgr, det_size: int):
    """Detect on the original frame, then retry rotations when no face is found."""

    import numpy as np

    rows = _detect_rows(detector, bgr, det_size)
    if rows or not get_settings().face_detect_rotation_fallback:
        return rows
    height, width = bgr.shape[:2]
    for turns in (1, 2, 3):
        rotated = np.ascontiguousarray(np.rot90(bgr, turns))
        rotated_rows = _detect_rows(detector, rotated, det_size)
        if rotated_rows:
            logger.info("Wajah terdeteksi setelah rotasi %d derajat", turns * 90)
            return [
                _map_row_from_rotated(row, width, height, turns) for row in rotated_rows
            ]
    return rows


def _quality_gates(
    bgr,
    row,
    settings: Settings,
    bbox: tuple[float, float, float, float],
    min_bbox: int,
    min_sharpness: float,
) -> dict[str, Any]:
    import cv2
    import numpy as np

    x1, y1, x2, y2 = bbox
    width = max(0.0, x2 - x1)
    height = max(0.0, y2 - y1)
    det_score = float(row[14]) if len(row) > 14 else 0.0
    quality: dict[str, Any] = {
        "engine": ENGINE_SFACE,
        "model": ENGINE_SFACE,
        "det_score": round(det_score, 4),
        "bbox": [round(value, 2) for value in bbox],
        "width": int(bgr.shape[1]),
        "height": int(bgr.shape[0]),
    }
    if min(width, height) < min_bbox:
        raise FaceValidationError(
            "FACE_TOO_SMALL",
            "Wajah terlalu kecil. Dekatkan wajah ke kamera lalu coba lagi.",
        )
    if det_score < settings.face_min_det_score:
        raise FaceValidationError(
            "FACE_LOW_DETECTION_SCORE",
            "Wajah tidak cukup jelas terdeteksi. Coba lagi dengan pencahayaan lebih baik.",
        )

    landmarks = np.asarray(row[4:14], dtype=np.float32).reshape(5, 2)
    quality["landmarks"] = [
        [round(float(point[0]), 2), round(float(point[1]), 2)] for point in landmarks
    ]
    left_eye, right_eye, nose = landmarks[0], landmarks[1], landmarks[2]
    eye_dx = float(right_eye[0] - left_eye[0])
    eye_dy = float(right_eye[1] - left_eye[1])
    roll = math.degrees(math.atan2(eye_dy, eye_dx))
    eye_center_x = float((left_eye[0] + right_eye[0]) / 2.0)
    yaw_proxy = float(nose[0] - eye_center_x) / max(width, 1.0)
    yaw = yaw_proxy * 90.0
    quality.update(pitch=None, yaw=round(yaw, 2), roll=round(roll, 2))
    if abs(yaw) > settings.face_max_yaw or abs(roll) > settings.face_max_roll:
        raise FaceValidationError(
            "FACE_POSE_TOO_EXTREME",
            "Posisi wajah terlalu miring. Hadapkan wajah lurus ke kamera.",
        )

    height_px, width_px = bgr.shape[:2]
    left = max(0, min(int(x1), width_px - 1))
    top = max(0, min(int(y1), height_px - 1))
    right = max(left + 1, min(int(x2), width_px))
    bottom = max(top + 1, min(int(y2), height_px))
    quality["edge_cropped"] = bool(x1 < 0 or y1 < 0 or x2 > width_px or y2 > height_px)
    crop = bgr[top:bottom, left:right]
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    brightness = float(np.mean(gray))
    quality.update(sharpness=round(sharpness, 2), brightness=round(brightness, 2))
    if sharpness < min_sharpness:
        raise FaceValidationError(
            "FACE_TOO_BLURRY",
            "Foto terlalu blur. Tahan kamera tetap lalu coba lagi.",
        )
    if brightness < settings.face_min_brightness:
        raise FaceValidationError(
            "FACE_TOO_DARK",
            "Foto terlalu gelap. Cari tempat dengan pencahayaan lebih baik.",
        )
    return quality


def _extract_one(
    recognizer,
    bgr,
    row,
    settings: Settings,
    min_bbox: int,
    min_sharpness: float,
) -> FaceExtraction:
    import numpy as np

    bbox = tuple(
        float(value)
        for value in (
            row[0],
            row[1],
            row[0] + row[2],
            row[1] + row[3],
        )
    )
    quality = _quality_gates(bgr, row, settings, bbox, min_bbox, min_sharpness)
    aligned = recognizer.alignCrop(bgr, row)
    feature = recognizer.feature(aligned)
    values = np.asarray(feature, dtype=np.float32).reshape(-1).tolist()
    if len(values) != settings.face_embedding_dim:
        raise FaceValidationError(
            "FACE_INVALID_EMBEDDING",
            "Template wajah tidak valid (dimensi embedding tidak sesuai).",
        )
    return FaceExtraction(
        embedding=_normalize(values),
        model_name=ENGINE_SFACE,
        quality=quality,
    )


def _load_models() -> tuple[Any, Any]:
    try:
        return get_sface_models()
    except FaceEngineUnavailable:
        _set_status(_STATUS_UNAVAILABLE)
        raise
    except Exception as exc:  # pragma: no cover - depends on model/OpenCV
        logger.exception("Model SFace/YuNet gagal dimuat")
        _set_status(_STATUS_UNAVAILABLE)
        raise FaceEngineUnavailable() from exc


def extract_faces(
    image_bytes: bytes,
    *,
    single: bool = False,
    min_sharpness: float | None = None,
    det_size: int | None = None,
    min_bbox: int | None = None,
    max_faces: int | None = None,
) -> list[FaceExtraction]:
    """Extract every face (or exactly one for enrollment/single verification).

    Bulk mode returns low-quality faces with ``error_code``/``error_message`` so
    the UI can explain which student needs to move closer. Single mode raises so
    the existing API error contract is unchanged.
    """

    settings = get_settings()
    if not settings.face_enabled:
        raise FaceEngineUnavailable("Fitur verifikasi wajah tidak aktif.")
    if settings.face_engine == ENGINE_STUB:
        validate_engine_configuration(settings)
        decode_image(image_bytes)
        return [
            FaceExtraction(
                embedding=_stub_embedding(image_bytes),
                model_name=ENGINE_STUB,
                quality={"engine": ENGINE_STUB},
            )
        ]
    if settings.face_engine != ENGINE_SFACE:
        raise FaceEngineUnavailable()

    image = decode_image(image_bytes)
    detector, recognizer = _load_models()
    bgr = _to_bgr(image)
    effective_det_size = (
        det_size
        if det_size is not None
        else (settings.face_det_size if single else settings.face_bulk_det_size)
    )
    effective_min_bbox = (
        min_bbox
        if min_bbox is not None
        else (settings.face_min_bbox if single else settings.face_bulk_min_bbox)
    )
    sharpness_floor = (
        min_sharpness
        if min_sharpness is not None
        else (
            settings.face_min_sharpness if single else settings.face_bulk_min_sharpness
        )
    )

    with _inference_semaphore():
        rows = _detect_faces_with_fallback(detector, bgr, effective_det_size)
        if not rows:
            raise FaceValidationError(
                "FACE_NOT_DETECTED",
                "Wajah tidak terdeteksi. Pastikan wajah terlihat jelas di kamera.",
            )
        rows = sorted(rows, key=lambda row: (float(row[0]), float(row[1])))
        if not single and max_faces is not None:
            # Realtime frames process only the largest/nearest faces; boxes
            # beyond this limit are intentionally omitted to protect latency.
            rows = sorted(
                rows,
                key=lambda row: float(row[2]) * float(row[3]),
                reverse=True,
            )[:max_faces]
        if single and len(rows) > 1:
            raise FaceValidationError(
                "FACE_MULTIPLE_DETECTED",
                "Terdeteksi lebih dari satu wajah. Pastikan hanya satu siswa di dalam bingkai.",
            )
        if not single and len(rows) > settings.face_bulk_max_faces:
            raise FaceValidationError(
                "FACE_TOO_MANY_DETECTED",
                f"Terdeteksi {len(rows)} wajah. Maksimum "
                f"{settings.face_bulk_max_faces}; pecah menjadi beberapa kelompok.",
            )
        results: list[FaceExtraction] = []
        for row in rows:
            try:
                results.append(
                    _extract_one(
                        recognizer,
                        bgr,
                        row,
                        settings,
                        effective_min_bbox,
                        sharpness_floor,
                    )
                )
            except FaceValidationError as exc:
                if single:
                    raise
                results.append(
                    FaceExtraction(
                        embedding=None,
                        model_name=ENGINE_SFACE,
                        quality={
                            "engine": ENGINE_SFACE,
                            "bbox": [
                                round(float(row[0]), 2),
                                round(float(row[1]), 2),
                                round(float(row[0] + row[2]), 2),
                                round(float(row[1] + row[3]), 2),
                            ],
                            "width": int(bgr.shape[1]),
                            "height": int(bgr.shape[0]),
                            "det_score": round(float(row[14]), 4),
                        },
                        error_code=exc.code,
                        error_message=exc.message,
                    )
                )
    return results


def extract_face_embedding(
    image_bytes: bytes, *, min_sharpness: float | None = None
) -> FaceExtraction:
    """Decode one photo and return a normalized 128-d SFace embedding."""

    faces = extract_faces(image_bytes, single=True, min_sharpness=min_sharpness)
    if not faces:
        raise FaceValidationError(
            "FACE_NOT_DETECTED",
            "Wajah tidak terdeteksi. Pastikan wajah terlihat jelas di kamera.",
        )
    face = faces[0]
    if face.error_code:
        raise FaceValidationError(
            face.error_code, face.error_message or "Wajah tidak valid."
        )
    if not face.embedding:
        raise FaceValidationError(
            "FACE_INVALID_EMBEDDING",
            "Wajah terdeteksi tetapi gagal dibuatkan template. Coba lagi.",
        )
    return face


def _set_status(status: str) -> None:
    global _ENGINE_STATUS
    _ENGINE_STATUS = status


def warmup() -> str:
    """Load the engine during startup; never crash the API when it fails."""

    settings = get_settings()
    if not settings.face_enabled:
        _set_status(_STATUS_DISABLED)
        return _ENGINE_STATUS
    if settings.face_engine == ENGINE_STUB:
        validate_engine_configuration(settings)
        _set_status(_STATUS_READY)
        return _ENGINE_STATUS
    if not settings.face_warmup_on_startup:
        _set_status(_STATUS_NOT_LOADED)
        return _ENGINE_STATUS
    try:
        _load_models()
    except Exception:
        logger.exception(
            "Model SFace/YuNet gagal dimuat saat startup; "
            "verifikasi wajah akan mengembalikan 503"
        )
        _set_status(_STATUS_UNAVAILABLE)
        return _ENGINE_STATUS
    _set_status(_STATUS_READY)
    logger.info("Model face recognition %s siap", settings.face_model_name)
    return _ENGINE_STATUS


def engine_status() -> str:
    if not get_settings().face_enabled:
        return _STATUS_DISABLED
    return _ENGINE_STATUS


def engine_name() -> str:
    return get_settings().face_engine
