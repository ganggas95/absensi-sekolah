"""Admin-only face recognition sandbox.

This service analyzes an uploaded image or realtime frame and returns detected
faces plus the nearest enrolled students. It never records attendance and never
persists the uploaded photo.
"""

from __future__ import annotations

import time
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.face import FaceValidationError, extract_faces
from app.models import Rombel, Student
from app.schemas import (
    FacePreviewOut,
    FaceTestCandidateOut,
    FaceTestFaceOut,
    FaceTestOut,
    FaceVerifyStudent,
)
from app.services.face_attendance import best_student_matches, decide_match


def _student_payload(student: Student, db: Session) -> FaceVerifyStudent:
    rombel = db.get(Rombel, student.rombel_id) if student.rombel_id else None
    return FaceVerifyStudent(
        id=student.id,
        full_name=student.full_name,
        nisn=student.nisn,
        rombel_name=rombel.name if rombel else None,
    )


def _candidate_student_ids(db: Session, rombel_id: UUID | None) -> list[UUID]:
    query = db.query(Student.id).filter(Student.is_active.is_(True))
    if rombel_id is not None:
        if not db.get(Rombel, rombel_id):
            raise HTTPException(status_code=404, detail="Rombel tidak ditemukan")
        query = query.filter(Student.rombel_id == rombel_id)
    return [row[0] for row in query.all()]


def _effective_values(
    threshold: float | None, margin: float | None
) -> tuple[float, float]:
    settings = get_settings()
    effective_threshold = (
        settings.face_match_threshold if threshold is None else threshold
    )
    effective_margin = settings.face_match_margin if margin is None else margin
    if not 0.0 <= effective_threshold <= 1.0:
        raise HTTPException(status_code=422, detail="Threshold harus antara 0 dan 1")
    if not 0.0 <= effective_margin <= 1.0:
        raise HTTPException(status_code=422, detail="Margin harus antara 0 dan 1")
    return effective_threshold, effective_margin


def _analyze_extractions(
    db: Session,
    extractions,
    candidate_ids: list[UUID],
    effective_threshold: float,
    effective_margin: float,
) -> tuple[list[FaceTestFaceOut], int | None, int | None]:
    faces: list[FaceTestFaceOut] = []
    width = None
    height = None

    for index, extraction in enumerate(extractions):
        quality = extraction.quality
        width = width or quality.get("width")
        height = height or quality.get("height")
        bbox = quality.get("bbox")
        if extraction.error_code or not extraction.embedding:
            faces.append(
                FaceTestFaceOut(
                    index=index,
                    bbox=bbox,
                    quality=quality,
                    status="LOW_QUALITY",
                    reason=extraction.error_code or "FACE_INVALID",
                    message=extraction.error_message
                    or "Wajah tidak memenuhi kualitas minimal.",
                )
            )
            continue

        matches = best_student_matches(db, extraction.embedding, candidate_ids, limit=5)
        if not matches:
            faces.append(
                FaceTestFaceOut(
                    index=index,
                    bbox=bbox,
                    quality=quality,
                    status="NO_MATCH",
                    reason="NO_ENROLLED_FACES",
                    message=(
                        "Belum ada siswa pada cakupan ini yang memiliki template wajah."
                    ),
                )
            )
            continue

        candidates: list[FaceTestCandidateOut] = []
        for student_id, distance in matches:
            student = db.get(Student, student_id)
            if student:
                candidates.append(
                    FaceTestCandidateOut(
                        student=_student_payload(student, db),
                        similarity=round(1.0 - float(distance), 4),
                    )
                )
        reason, similarity, matched_id = decide_match(
            matches[:2],
            threshold=effective_threshold,
            margin=effective_margin,
        )
        rounded = round(similarity, 4) if similarity is not None else None
        matched_student = next(
            (
                candidate
                for candidate in candidates
                if candidate.student.id == matched_id
            ),
            None,
        )
        if reason == "MATCHED" and matched_student:
            faces.append(
                FaceTestFaceOut(
                    index=index,
                    bbox=bbox,
                    quality=quality,
                    status="MATCHED",
                    reason=reason,
                    message=f"Wajah cocok dengan {matched_student.student.full_name}.",
                    similarity=rounded,
                    student=matched_student.student,
                    candidates=candidates,
                )
            )
        elif reason == "AMBIGUOUS":
            faces.append(
                FaceTestFaceOut(
                    index=index,
                    bbox=bbox,
                    quality=quality,
                    status="AMBIGUOUS",
                    reason=reason,
                    message=(
                        "Wajah mirip dengan lebih dari satu siswa. "
                        "Gunakan foto yang lebih jelas atau catat manual."
                    ),
                    similarity=rounded,
                    candidates=candidates,
                )
            )
        else:
            faces.append(
                FaceTestFaceOut(
                    index=index,
                    bbox=bbox,
                    quality=quality,
                    status="NO_MATCH",
                    reason=reason,
                    message=(
                        "Wajah tidak dikenali pada cakupan siswa ini. "
                        "Periksa template atau threshold."
                    ),
                    similarity=rounded,
                    candidates=candidates,
                )
            )
    return faces, width, height


def _primary_face(faces: list[FaceTestFaceOut]) -> FaceTestFaceOut | None:
    with_bbox = [face for face in faces if face.bbox and len(face.bbox) == 4]
    if not with_bbox:
        return faces[0] if faces else None
    return max(
        with_bbox,
        key=lambda face: (face.bbox[2] - face.bbox[0]) * (face.bbox[3] - face.bbox[1]),
    )


def test_face_recognition(
    db: Session,
    image_bytes: bytes,
    *,
    rombel_id: UUID | None = None,
    threshold: float | None = None,
    margin: float | None = None,
) -> FaceTestOut:
    effective_threshold, effective_margin = _effective_values(threshold, margin)
    candidate_ids = _candidate_student_ids(db, rombel_id)
    extractions = extract_faces(image_bytes, single=False)
    faces, width, height = _analyze_extractions(
        db,
        extractions,
        candidate_ids,
        effective_threshold,
        effective_margin,
    )
    settings = get_settings()
    return FaceTestOut(
        faces=faces,
        count=len(faces),
        matched_count=sum(1 for face in faces if face.status == "MATCHED"),
        candidates_count=len(candidate_ids),
        threshold=effective_threshold,
        margin=effective_margin,
        model_name=settings.face_model_name,
        engine=settings.face_engine,
        width=width,
        height=height,
    )


def test_face_frame(
    db: Session,
    image_bytes: bytes,
    *,
    rombel_id: UUID | None = None,
    threshold: float | None = None,
    margin: float | None = None,
) -> FacePreviewOut:
    """Analyze one realtime frame; no face is a normal empty result, not an error."""

    started = time.perf_counter()
    settings = get_settings()
    effective_threshold, effective_margin = _effective_values(threshold, margin)
    candidate_ids = _candidate_student_ids(db, rombel_id)
    try:
        extractions = extract_faces(
            image_bytes,
            det_size=settings.face_test_realtime_det_size,
            max_faces=settings.face_test_realtime_max_faces,
        )
    except FaceValidationError as exc:
        if exc.code == "FACE_NOT_DETECTED":
            return FacePreviewOut(
                primary=None,
                faces=[],
                threshold=effective_threshold,
                margin=effective_margin,
                model_name=settings.face_model_name,
                engine=settings.face_engine,
                processing_ms=round((time.perf_counter() - started) * 1000),
                message="Wajah tidak terdeteksi.",
            )
        raise
    faces, width, height = _analyze_extractions(
        db,
        extractions,
        candidate_ids,
        effective_threshold,
        effective_margin,
    )
    return FacePreviewOut(
        primary=_primary_face(faces),
        faces=faces,
        threshold=effective_threshold,
        margin=effective_margin,
        model_name=settings.face_model_name,
        engine=settings.face_engine,
        width=width,
        height=height,
        processing_ms=round((time.perf_counter() - started) * 1000),
    )
