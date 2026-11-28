"""Face verification inside an open KBM attendance session."""

from __future__ import annotations

import math
import time
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.face import FaceValidationError, extract_face_embedding, extract_faces
from app.models import (
    AttendanceStatus,
    DailyAttendance,
    Rombel,
    ScheduleEvent,
    Student,
    StudentFace,
    User,
)
from app.schemas import (
    BulkFaceItemOut,
    BulkFaceRecordItem,
    BulkFaceRecordOut,
    BulkFaceRecordedItem,
    BulkFaceVerifyOut,
    DailyOut,
    FaceVerifyOut,
    FaceVerifyStudent,
)
from app.services.attendance_records import (
    get_open_session_for_today,
    record_student,
)

RECORDING_SOURCE_FACE = "FACE"


def _cosine_similarity(left: list[float], right: list[float]) -> float:
    if len(left) != len(right):
        return 0.0
    dot = sum(float(a) * float(b) for a, b in zip(left, right))
    left_norm = math.sqrt(sum(float(a) * float(a) for a in left))
    right_norm = math.sqrt(sum(float(b) * float(b) for b in right))
    if left_norm == 0 or right_norm == 0:
        return 0.0
    value = dot / (left_norm * right_norm)
    return max(-1.0, min(1.0, value))


def candidate_student_ids(db: Session, schedule: ScheduleEvent) -> list[UUID]:
    rows = (
        db.query(Student.id)
        .filter(
            Student.rombel_id.in_(schedule.rombel_ids),
            Student.is_active.is_(True),
        )
        .all()
    )
    return [row[0] for row in rows]


def _best_matches_postgres(
    db: Session,
    embedding: list[float],
    student_ids: list[UUID],
    limit: int,
) -> list[tuple[UUID, float]]:
    settings = get_settings()
    distance = StudentFace.embedding.cosine_distance(embedding)
    base = (
        select(
            StudentFace.student_id.label("student_id"),
            distance.label("distance"),
        )
        .join(Student, Student.id == StudentFace.student_id)
        .where(
            StudentFace.student_id.in_(student_ids),
            Student.is_active.is_(True),
        )
    )
    if settings.face_use_vector_index:
        # Top-k rows (HNSW) then aggregate per student. ``k = limit *
        # max_templates`` guarantees the best row of the two nearest students
        # is inside the candidate set even when one student owns every template.
        top_k = max(limit, limit * settings.face_max_templates_per_student)
        nearest = base.order_by(distance.asc()).limit(top_k).subquery()
        per_student = func.min(nearest.c.distance)
        stmt = (
            select(
                nearest.c.student_id,
                per_student.label("distance"),
            )
            .group_by(nearest.c.student_id)
            .order_by(per_student.asc())
            .limit(limit)
        )
    else:
        nearest = base.subquery()
        per_student = func.min(nearest.c.distance)
        stmt = (
            select(
                nearest.c.student_id,
                per_student.label("distance"),
            )
            .group_by(nearest.c.student_id)
            .order_by(per_student.asc())
            .limit(limit)
        )
    return [(row[0], float(row[1])) for row in db.execute(stmt).all()]


def _best_matches_python(
    db: Session,
    embedding: list[float],
    student_ids: list[UUID],
    limit: int,
) -> list[tuple[UUID, float]]:
    """Dialect fallback used by the SQLite unit tests (same aggregation semantics)."""

    rows = (
        db.query(StudentFace.student_id, StudentFace.embedding)
        .join(Student, Student.id == StudentFace.student_id)
        .filter(
            StudentFace.student_id.in_(student_ids),
            Student.is_active.is_(True),
        )
        .all()
    )
    best: dict[UUID, float] = {}
    for student_id, template_embedding in rows:
        if not template_embedding:
            continue
        distance = 1.0 - _cosine_similarity(embedding, list(template_embedding))
        if student_id not in best or distance < best[student_id]:
            best[student_id] = distance
    return sorted(best.items(), key=lambda item: item[1])[:limit]


def best_student_matches(
    db: Session,
    embedding: list[float],
    student_ids: list[UUID],
    limit: int = 2,
) -> list[tuple[UUID, float]]:
    if not student_ids:
        return []
    dialect = db.get_bind().dialect.name
    if dialect == "postgresql":
        return _best_matches_postgres(db, embedding, student_ids, limit)
    return _best_matches_python(db, embedding, student_ids, limit)


def decide_match(
    matches: list[tuple[UUID, float]], threshold: float, margin: float
) -> tuple[str, float | None, UUID | None]:
    """Return ``(reason, similarity, student_id)`` for the ranked per-student matches."""

    if not matches:
        return "NO_ENROLLED_FACES", None, None
    best_id, best_distance = matches[0]
    best_similarity = 1.0 - best_distance
    if best_similarity < threshold:
        return "NO_MATCH", best_similarity, None
    if len(matches) > 1:
        second_similarity = 1.0 - matches[1][1]
        if best_similarity - second_similarity < margin:
            return "AMBIGUOUS", best_similarity, None
    return "MATCHED", best_similarity, best_id


def _student_payload(student: Student, db: Session) -> FaceVerifyStudent:
    rombel = db.get(Rombel, student.rombel_id) if student.rombel_id else None
    return FaceVerifyStudent(
        id=student.id,
        full_name=student.full_name,
        nisn=student.nisn,
        rombel_name=rombel.name if rombel else None,
    )


def verify_session_face(
    db: Session,
    *,
    session_id: UUID,
    user: User,
    image_bytes: bytes,
    check_in: bool = True,
) -> FaceVerifyOut:
    """Match one uploaded face against the students of an open session.

    Matching outcomes are returned as HTTP 200 with ``matched``/``reason`` so the
    client can guide the user and retry. Input and engine problems stay 422/503.
    """

    session, schedule = get_open_session_for_today(db, session_id, user)
    student_ids = candidate_student_ids(db, schedule)
    if not student_ids:
        raise HTTPException(
            status_code=422,
            detail="Belum ada siswa aktif pada rombel jadwal ini",
        )

    extraction = extract_face_embedding(image_bytes)
    settings = get_settings()
    matches = best_student_matches(db, extraction.embedding, student_ids, limit=2)
    reason, similarity, student_id = decide_match(
        matches,
        threshold=settings.face_match_threshold,
        margin=settings.face_match_margin,
    )
    rounded = round(similarity, 4) if similarity is not None else None

    if reason == "NO_ENROLLED_FACES":
        return FaceVerifyOut(
            matched=False,
            reason=reason,
            message=(
                "Belum ada siswa di rombel ini yang memiliki data wajah. "
                "Daftarkan wajah siswa terlebih dahulu."
            ),
        )
    if reason == "NO_MATCH":
        return FaceVerifyOut(
            matched=False,
            reason=reason,
            message=(
                "Wajah tidak dikenali pada daftar siswa rombel ini. "
                "Coba lagi dengan pencahayaan yang lebih baik."
            ),
            similarity=rounded,
        )
    if reason == "AMBIGUOUS":
        return FaceVerifyOut(
            matched=False,
            reason=reason,
            message=(
                "Wajah mirip dengan lebih dari satu siswa. "
                "Minta siswa menghadap kamera dengan jelas atau catat manual."
            ),
            similarity=rounded,
        )

    student = db.get(Student, student_id) if student_id else None
    if not student or not student.is_active:
        return FaceVerifyOut(
            matched=False,
            reason="NO_MATCH",
            message="Siswa tidak ditemukan atau tidak aktif.",
            similarity=rounded,
        )

    record, already_recorded = record_student(
        db,
        session,
        schedule,
        student,
        check_in=check_in,
        source=RECORDING_SOURCE_FACE,
        similarity=rounded,
    )
    attendance = DailyOut.model_validate(record)
    attendance.student_name = student.full_name
    if already_recorded:
        message = f"{student.full_name} sudah tercatat pada sesi ini."
    elif not check_in:
        message = f"{student.full_name} tercatat absen pulang."
    elif record.status == AttendanceStatus.TERLAMBAT:
        message = f"{student.full_name} tercatat sebagai terlambat."
    else:
        message = f"{student.full_name} berhasil tercatat hadir."
    return FaceVerifyOut(
        matched=True,
        reason="MATCHED",
        message=message,
        similarity=rounded,
        student=_student_payload(student, db),
        attendance=attendance,
        already_recorded=already_recorded,
    )


def _already_checked_in(
    db: Session,
    session,
    schedule: ScheduleEvent,
    student_id: UUID,
) -> bool:
    return (
        db.query(DailyAttendance.id)
        .filter(
            DailyAttendance.student_id == student_id,
            DailyAttendance.schedule_event_id == schedule.id,
            DailyAttendance.date == session.session_date,
            DailyAttendance.check_in_time.isnot(None),
        )
        .first()
        is not None
    )


def verify_session_faces_bulk(
    db: Session,
    *,
    session_id: UUID,
    user: User,
    image_bytes: bytes,
    det_size: int | None = None,
    max_faces: int | None = None,
    allow_empty: bool = False,
) -> BulkFaceVerifyOut:
    """Preview attendance for every face in one group photo.

    This never records attendance. The teacher reviews the returned matches and
    calls the record endpoint with the selected students.
    """

    session, schedule = get_open_session_for_today(db, session_id, user)
    student_ids = candidate_student_ids(db, schedule)
    if not student_ids:
        raise HTTPException(
            status_code=422,
            detail="Belum ada siswa aktif pada rombel jadwal ini",
        )

    started = time.perf_counter()
    settings = get_settings()
    try:
        extractions = extract_faces(
            image_bytes,
            single=False,
            det_size=det_size,
            max_faces=max_faces,
        )
    except FaceValidationError as exc:
        if allow_empty and exc.code == "FACE_NOT_DETECTED":
            return BulkFaceVerifyOut(
                faces=[],
                matched_count=0,
                unknown_count=0,
                message="Wajah tidak terdeteksi.",
                processing_ms=round((time.perf_counter() - started) * 1000),
            )
        raise
    faces: list[BulkFaceItemOut] = []
    for index, extraction in enumerate(extractions):
        bbox = extraction.quality.get("bbox")
        if extraction.error_code or not extraction.embedding:
            faces.append(
                BulkFaceItemOut(
                    index=index,
                    bbox=bbox,
                    quality=extraction.quality,
                    status="LOW_QUALITY",
                    reason=extraction.error_code or "FACE_INVALID",
                    message=extraction.error_message
                    or "Wajah tidak memenuhi kualitas minimal.",
                )
            )
            continue

        matches = best_student_matches(db, extraction.embedding, student_ids, limit=2)
        reason, similarity, student_id = decide_match(
            matches,
            threshold=settings.face_match_threshold,
            margin=settings.face_match_margin,
        )
        rounded = round(similarity, 4) if similarity is not None else None
        if reason == "NO_ENROLLED_FACES":
            faces.append(
                BulkFaceItemOut(
                    index=index,
                    bbox=bbox,
                    quality=extraction.quality,
                    status="NO_MATCH",
                    reason=reason,
                    message=(
                        "Belum ada siswa di rombel ini yang memiliki data wajah. "
                        "Daftarkan wajah siswa terlebih dahulu."
                    ),
                )
            )
            continue
        if reason == "NO_MATCH":
            faces.append(
                BulkFaceItemOut(
                    index=index,
                    bbox=bbox,
                    quality=extraction.quality,
                    status="NO_MATCH",
                    reason=reason,
                    message=(
                        "Wajah tidak dikenali pada daftar siswa rombel ini. "
                        "Minta siswa menghadap kamera atau catat manual."
                    ),
                    similarity=rounded,
                )
            )
            continue
        if reason == "AMBIGUOUS":
            faces.append(
                BulkFaceItemOut(
                    index=index,
                    bbox=bbox,
                    quality=extraction.quality,
                    status="AMBIGUOUS",
                    reason=reason,
                    message=(
                        "Wajah mirip dengan lebih dari satu siswa. "
                        "Catat manual atau minta siswa menghadap kamera dengan jelas."
                    ),
                    similarity=rounded,
                )
            )
            continue

        student = db.get(Student, student_id) if student_id else None
        if not student or not student.is_active:
            faces.append(
                BulkFaceItemOut(
                    index=index,
                    bbox=bbox,
                    quality=extraction.quality,
                    status="NO_MATCH",
                    reason="NO_MATCH",
                    message="Siswa tidak ditemukan atau tidak aktif.",
                    similarity=rounded,
                )
            )
            continue

        already = _already_checked_in(db, session, schedule, student.id)
        faces.append(
            BulkFaceItemOut(
                index=index,
                bbox=bbox,
                quality=extraction.quality,
                status="MATCHED",
                reason=reason,
                message=(
                    f"{student.full_name} sudah tercatat pada sesi ini."
                    if already
                    else f"Wajah cocok dengan {student.full_name}."
                ),
                similarity=rounded,
                student=_student_payload(student, db),
                already_recorded=already,
            )
        )

    # One student can only be selected once. Keep the best-scoring face and mark
    # the others as duplicates so the teacher does not record twice.
    best_by_student: dict[UUID, int] = {}
    for face in faces:
        if face.status != "MATCHED" or face.student is None:
            continue
        current = best_by_student.get(face.student.id)
        if current is None or (face.similarity or 0) > (faces[current].similarity or 0):
            best_by_student[face.student.id] = face.index
    for face in faces:
        if face.status != "MATCHED" or face.student is None:
            continue
        if best_by_student.get(face.student.id) != face.index:
            face.status = "DUPLICATE"
            face.reason = "DUPLICATE"
            face.message = (
                f"Wajah lain lebih cocok dengan {face.student.full_name}; "
                "hanya satu wajah yang dipakai."
            )

    matched_count = sum(1 for face in faces if face.status == "MATCHED")
    unknown_count = len(faces) - matched_count
    if not faces:
        message = "Tidak ada wajah yang dapat diproses."
    elif matched_count == 0:
        message = (
            f"{len(faces)} wajah terdeteksi, tetapi tidak ada yang dapat "
            "dicocokkan. Periksa pencahayaan atau catat manual."
        )
    else:
        message = (
            f"{len(faces)} wajah terdeteksi; {matched_count} cocok dan siap "
            "dikonfirmasi."
        )
    width = next(
        (
            extraction.quality.get("width")
            for extraction in extractions
            if extraction.quality.get("width")
        ),
        None,
    )
    height = next(
        (
            extraction.quality.get("height")
            for extraction in extractions
            if extraction.quality.get("height")
        ),
        None,
    )
    return BulkFaceVerifyOut(
        faces=faces,
        matched_count=matched_count,
        unknown_count=unknown_count,
        message=message,
        width=width,
        height=height,
        processing_ms=round((time.perf_counter() - started) * 1000),
    )


def record_session_faces_bulk(
    db: Session,
    *,
    session_id: UUID,
    user: User,
    matches: list[BulkFaceRecordItem],
) -> BulkFaceRecordOut:
    """Record the teacher-confirmed bulk matches in one transaction."""

    session, schedule = get_open_session_for_today(db, session_id, user)
    settings = get_settings()
    if len(matches) > settings.face_bulk_max_faces:
        raise HTTPException(
            status_code=422,
            detail=(
                f"Maksimum {settings.face_bulk_max_faces} siswa per pencatatan bulk."
            ),
        )

    unique: dict[UUID, BulkFaceRecordItem] = {}
    for item in matches:
        unique.setdefault(item.student_id, item)

    students: list[tuple[Student, BulkFaceRecordItem]] = []
    for student_id, item in unique.items():
        student = db.get(Student, student_id)
        if not student or not student.is_active:
            raise HTTPException(
                status_code=422,
                detail="Siswa tidak ditemukan atau tidak aktif",
            )
        if student.rombel_id not in schedule.rombel_ids:
            raise HTTPException(
                status_code=422,
                detail="Siswa bukan peserta pada rombel jadwal ini",
            )
        students.append((student, item))

    recorded: list[BulkFaceRecordedItem] = []
    already_count = 0
    try:
        for student, item in students:
            row, already = record_student(
                db,
                session,
                schedule,
                student,
                check_in=True,
                source=RECORDING_SOURCE_FACE,
                similarity=item.similarity,
                commit=False,
            )
            attendance = DailyOut.model_validate(row)
            attendance.student_name = student.full_name
            recorded.append(
                BulkFaceRecordedItem(
                    student_id=student.id,
                    full_name=student.full_name,
                    already_recorded=already,
                    attendance=attendance,
                )
            )
            if already:
                already_count += 1
        db.commit()
    except Exception:
        db.rollback()
        raise

    recorded_count = len(recorded) - already_count
    if recorded_count and already_count:
        message = f"{recorded_count} siswa tercatat; {already_count} sudah tercatat."
    elif recorded_count:
        message = f"{recorded_count} siswa berhasil tercatat."
    elif already_count:
        message = "Semua siswa yang dipilih sudah tercatat pada sesi ini."
    else:
        message = "Tidak ada siswa yang dicatat."
    return BulkFaceRecordOut(
        recorded=recorded,
        recorded_count=recorded_count,
        already_count=already_count,
        message=message,
    )
