"""Face template enrollment, listing, deletion, and audit trail."""

from __future__ import annotations

import hashlib
import logging
import struct
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.face import (
    FaceEngineUnavailable,
    FaceValidationError,
    extract_face_embedding,
)
from app.models import FaceAuditLog, Student, StudentFace, User
from app.photo_storage import photo_path_from_url
from app.schemas import (
    FaceEnrollOut,
    FaceEnrollResult,
    FaceTemplateListOut,
    FaceTemplateOut,
)

logger = logging.getLogger(__name__)

SOURCE_ADMIN_UPLOAD = "ADMIN_UPLOAD"
SOURCE_PHOTO_IMPORT = "PHOTO_IMPORT"


def embedding_hash(embedding: list[float]) -> str:
    """Stable hash of the normalized embedding for exact de-duplication."""

    payload = b"".join(struct.pack("<f", float(value)) for value in embedding)
    return hashlib.sha256(payload).hexdigest()


def cosine_similarity(left: list[float], right: list[float]) -> float:
    if len(left) != len(right):
        return 0.0
    return sum(float(a) * float(b) for a, b in zip(left, right))


def count_templates(db: Session, student_id: UUID) -> int:
    return (
        db.query(func.count(StudentFace.id))
        .filter(StudentFace.student_id == student_id)
        .scalar()
        or 0
    )


def _audit(
    db: Session,
    student: Student,
    actor: User | None,
    action: str,
    detail: dict | None = None,
) -> None:
    db.add(
        FaceAuditLog(
            student_id=student.id,
            student_name=student.full_name,
            action=action,
            actor_id=actor.id if actor else None,
            actor_name=actor.full_name if actor else None,
            detail=detail,
        )
    )


def _require_student(student: Student | None) -> Student:
    if not student:
        raise HTTPException(status_code=404, detail="Siswa tidak ditemukan")
    if not student.is_active:
        raise HTTPException(
            status_code=422,
            detail="Siswa tidak aktif. Aktifkan kembali sebelum mendaftarkan wajah.",
        )
    return student


def enroll_faces(
    db: Session,
    student: Student,
    images: list[tuple[str, bytes]],
    actor: User | None,
    source: str = SOURCE_ADMIN_UPLOAD,
) -> FaceEnrollOut:
    """Validate and store one template per valid photo (partial success allowed)."""

    student = _require_student(student)
    settings = get_settings()
    if not images:
        raise HTTPException(status_code=422, detail="Pilih minimal satu foto wajah.")
    if len(images) > settings.face_enroll_max_files:
        raise HTTPException(
            status_code=422,
            detail=(
                "Maksimal "
                f"{settings.face_enroll_max_files} foto dalam satu pendaftaran."
            ),
        )

    templates = db.query(StudentFace).filter(StudentFace.student_id == student.id).all()
    max_templates = settings.face_max_templates_per_student
    if len(templates) >= max_templates:
        raise HTTPException(
            status_code=422,
            detail=(
                "Batas maksimum foto wajah tercapai. "
                "Hapus template lama terlebih dahulu."
            ),
        )

    results: list[FaceEnrollResult] = []
    known = list(templates)
    for filename, content in images:
        try:
            extraction = extract_face_embedding(
                content, min_sharpness=settings.face_enroll_min_sharpness
            )
        except FaceValidationError as exc:
            results.append(
                FaceEnrollResult(
                    filename=filename, stored=False, code=exc.code, message=exc.message
                )
            )
            continue
        except FaceEngineUnavailable:
            raise
        except Exception:
            logger.exception("Gagal memproses foto wajah %s", filename)
            results.append(
                FaceEnrollResult(
                    filename=filename,
                    stored=False,
                    code="FACE_PROCESSING_ERROR",
                    message="Foto gagal diproses. Coba foto lain.",
                )
            )
            continue

        new_hash = embedding_hash(extraction.embedding)
        duplicate = any(
            template.embedding_hash == new_hash
            or cosine_similarity(extraction.embedding, template.embedding)
            >= settings.face_dedup_similarity
            for template in known
        )
        if duplicate:
            results.append(
                FaceEnrollResult(
                    filename=filename,
                    stored=False,
                    code="FACE_DUPLICATE_TEMPLATE",
                    message="Foto ini mirip dengan template yang sudah terdaftar.",
                )
            )
            continue
        if len(known) >= max_templates:
            results.append(
                FaceEnrollResult(
                    filename=filename,
                    stored=False,
                    code="FACE_MAX_TEMPLATES_REACHED",
                    message="Batas maksimum foto wajah untuk siswa ini sudah tercapai.",
                )
            )
            continue

        template = StudentFace(
            student_id=student.id,
            embedding=extraction.embedding,
            embedding_hash=new_hash,
            model_name=extraction.model_name,
            source=source,
            quality=extraction.quality,
            created_by=actor.id if actor else None,
        )
        try:
            with db.begin_nested():
                db.add(template)
                db.flush()
        except IntegrityError:
            db.expunge(template)
            results.append(
                FaceEnrollResult(
                    filename=filename,
                    stored=False,
                    code="FACE_DUPLICATE_TEMPLATE",
                    message="Template wajah ini sudah terdaftar.",
                )
            )
            continue
        known.append(template)
        warning = None
        if (
            float(extraction.quality.get("sharpness") or 0)
            < settings.face_min_sharpness
        ):
            warning = (
                "Foto disimpan, tetapi dinilai kurang tajam. "
                "Tambahkan foto yang lebih jelas untuk hasil terbaik."
            )
        results.append(
            FaceEnrollResult(
                filename=filename,
                stored=True,
                face_id=template.id,
                message=warning,
            )
        )

    enrolled_count = sum(1 for result in results if result.stored)
    if enrolled_count == 0:
        db.rollback()
        first = next((result for result in results if result.message), None)
        detail = "Tidak ada foto wajah yang valid untuk disimpan."
        if first and first.message:
            detail = f"{detail} {first.message}"
        raise HTTPException(status_code=422, detail=detail)

    action = "IMPORT_PROFILE" if source == SOURCE_PHOTO_IMPORT else "ENROLL"
    _audit(
        db,
        student,
        actor,
        action,
        {
            "source": source,
            "enrolled": enrolled_count,
            "requested": len(images),
        },
    )
    db.commit()
    return FaceEnrollOut(
        student_id=student.id,
        enrolled_count=enrolled_count,
        template_count=count_templates(db, student.id),
        max_templates=max_templates,
        results=results,
    )


def enroll_from_profile_photo(
    db: Session, student: Student, actor: User | None
) -> FaceEnrollOut:
    student = _require_student(student)
    photo_path = photo_path_from_url(student.photo_url)
    if not photo_path or not photo_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Foto profil siswa belum tersedia. Unggah foto profil terlebih dahulu.",
        )
    return enroll_faces(
        db,
        student,
        [(photo_path.name, photo_path.read_bytes())],
        actor,
        source=SOURCE_PHOTO_IMPORT,
    )


def list_templates(db: Session, student: Student) -> FaceTemplateListOut:
    rows = (
        db.query(StudentFace, User.full_name)
        .outerjoin(User, User.id == StudentFace.created_by)
        .filter(StudentFace.student_id == student.id)
        .order_by(StudentFace.created_at, StudentFace.id)
        .all()
    )
    return FaceTemplateListOut(
        student_id=student.id,
        count=len(rows),
        max_templates=get_settings().face_max_templates_per_student,
        items=[
            FaceTemplateOut(
                id=template.id,
                student_id=template.student_id,
                model_name=template.model_name,
                source=template.source,
                quality=template.quality,
                created_at=template.created_at,
                created_by_name=created_by_name,
            )
            for template, created_by_name in rows
        ],
    )


def delete_template(
    db: Session, student: Student, face_id: UUID, actor: User | None
) -> None:
    template = db.get(StudentFace, face_id)
    if not template or template.student_id != student.id:
        raise HTTPException(status_code=404, detail="Template wajah tidak ditemukan")
    db.delete(template)
    _audit(
        db,
        student,
        actor,
        "DELETE",
        {"template_id": str(face_id), "source": template.source},
    )
    db.commit()


def purge_templates(db: Session, student: Student, actor: User | None) -> None:
    count = count_templates(db, student.id)
    db.query(StudentFace).filter(StudentFace.student_id == student.id).delete(
        synchronize_session=False
    )
    _audit(db, student, actor, "PURGE", {"deleted": count})
    db.commit()
