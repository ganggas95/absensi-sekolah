"""Admin endpoints for student face templates (biometric enrollment)."""

from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db import get_db
from app.deps import require_admin
from app.models import Student, User
from app.schemas import FaceEnrollOut, FacePreviewOut, FaceTemplateListOut, FaceTestOut
from app.services.face_enrollment import (
    delete_template,
    enroll_faces,
    enroll_from_profile_photo,
    list_templates,
    purge_templates,
)
from app.services.face_testing import test_face_frame, test_face_recognition
from app.services.face_uploads import read_face_upload

router = APIRouter(prefix="/api/v1/management")


def _get_student(db: Session, student_id: UUID) -> Student:
    student = db.get(Student, student_id)
    if not student:
        raise HTTPException(status_code=404, detail="Siswa tidak ditemukan")
    return student


@router.post(
    "/students/{student_id}/faces/enroll",
    response_model=FaceEnrollOut,
    status_code=201,
)
def enroll_student_faces(
    student_id: UUID,
    images: list[UploadFile] = File(...),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Register 1-5 face photos for a student. Only embeddings are stored."""

    settings = get_settings()
    if len(images) > settings.face_enroll_max_files:
        raise HTTPException(
            status_code=422,
            detail=(
                "Maksimal "
                f"{settings.face_enroll_max_files} foto dalam satu pendaftaran."
            ),
        )
    student = _get_student(db, student_id)
    payload = [
        (
            image.filename or f"foto-{index + 1}.jpg",
            read_face_upload(image, settings.face_upload_max_bytes),
        )
        for index, image in enumerate(images)
    ]
    return enroll_faces(db, student, payload, admin)


@router.post("/face-test", response_model=FaceTestOut)
def test_face(
    image: UploadFile = File(...),
    rombel_id: UUID | None = Form(None),
    threshold: float | None = Form(None),
    margin: float | None = Form(None),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Admin sandbox: detect faces and show nearest students without recording."""

    settings = get_settings()
    image_bytes = read_face_upload(image, settings.face_upload_max_bytes)
    return test_face_recognition(
        db,
        image_bytes,
        rombel_id=rombel_id,
        threshold=threshold,
        margin=margin,
    )


@router.post("/face-test/frame", response_model=FacePreviewOut)
def test_face_frame_endpoint(
    image: UploadFile = File(...),
    rombel_id: UUID | None = Form(None),
    threshold: float | None = Form(None),
    margin: float | None = Form(None),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Analyze one small realtime frame; no face returns an empty 200 payload."""

    settings = get_settings()
    image_bytes = read_face_upload(image, settings.face_upload_max_bytes)
    return test_face_frame(
        db,
        image_bytes,
        rombel_id=rombel_id,
        threshold=threshold,
        margin=margin,
    )


@router.get(
    "/students/{student_id}/faces",
    response_model=FaceTemplateListOut,
)
def list_student_faces(
    student_id: UUID,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """List template metadata only; embeddings are never returned."""

    return list_templates(db, _get_student(db, student_id))


@router.post(
    "/students/{student_id}/faces/enroll-from-photo",
    response_model=FaceEnrollOut,
    status_code=201,
)
def enroll_student_face_from_profile_photo(
    student_id: UUID,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Create a template from the student's stored ID-card photo."""

    return enroll_from_profile_photo(db, _get_student(db, student_id), admin)


@router.delete("/students/{student_id}/faces/{face_id}", status_code=204)
def delete_student_face(
    student_id: UUID,
    face_id: UUID,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    delete_template(db, _get_student(db, student_id), face_id, admin)


@router.delete("/students/{student_id}/faces", status_code=204)
def purge_student_faces(
    student_id: UUID,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Remove every template for a student (retention / graduate cleanup)."""

    purge_templates(db, _get_student(db, student_id), admin)
