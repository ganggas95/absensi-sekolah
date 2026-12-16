"""Workspace ekstrakurikuler: pembina, peserta, jadwal, absensi, dan nilai."""

from datetime import date, datetime, time, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.db import get_db
from app.deps import current_user, require_admin
from app.models import (
    AcademicYear,
    Extracurricular,
    ExtracurricularAdvisor,
    ExtracurricularAttendance,
    ExtracurricularGrade,
    ExtracurricularMeeting,
    ExtracurricularParticipant,
    ExtracurricularSchedule,
    ReportCard,
    ReportStatus,
    Role,
    Rombel,
    ScheduleEvent,
    ScheduleEventType,
    Semester,
    Student,
    Teacher,
    User,
)
from app.schemas import (
    ExtracurricularAdvisorCreate,
    ExtracurricularAdvisorOut,
    ExtracurricularAttendanceOut,
    ExtracurricularAttendanceUpdate,
    ExtracurricularGradeOut,
    ExtracurricularGradesOut,
    ExtracurricularGradesUpdate,
    ExtracurricularMeetingCreate,
    ExtracurricularMeetingOut,
    ExtracurricularMeetingSummary,
    ExtracurricularParticipantOut,
    ExtracurricularParticipantsAdd,
    ExtracurricularScheduleCreate,
    ExtracurricularScheduleOut,
    ExtracurricularScheduleUpdate,
    ExtracurricularStudentCandidateOut,
    ExtracurricularWorkspaceItem,
)
from app.services.attendance_records import local_today

router = APIRouter(prefix="/api/v1/extracurriculars")

MANAGER_ROLES = (Role.ADMIN, Role.GURU, Role.GURU_EKSKUL)
TEACHER_ROLES = (Role.GURU, Role.GURU_EKSKUL)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _clean(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


def _teacher_for(user: User, db: Session) -> Teacher | None:
    return (
        db.query(Teacher)
        .filter(Teacher.user_id == user.id, Teacher.is_active.is_(True))
        .first()
    )


def _require_access(activity: Extracurricular, user: User, db: Session) -> None:
    if user.role == Role.ADMIN:
        return
    if user.role not in TEACHER_ROLES:
        raise HTTPException(status_code=403, detail="Akses ekstrakurikuler diperlukan")
    teacher = _teacher_for(user, db)
    if not teacher:
        raise HTTPException(
            status_code=403,
            detail="Profil guru aktif tidak ditemukan untuk akun ini",
        )
    assigned = (
        db.query(ExtracurricularAdvisor)
        .filter(
            ExtracurricularAdvisor.extracurricular_id == activity.id,
            ExtracurricularAdvisor.teacher_id == teacher.id,
        )
        .first()
    )
    if not assigned:
        raise HTTPException(
            status_code=403,
            detail="Anda bukan pembina ekstrakurikuler ini",
        )


def _activity(db: Session, activity_id: UUID) -> Extracurricular:
    activity = db.get(Extracurricular, activity_id)
    if not activity:
        raise HTTPException(status_code=404, detail="Ekstrakurikuler tidak ditemukan")
    return activity


def _activity_for_user(
    db: Session, activity_id: UUID, user: User
) -> Extracurricular:
    activity = _activity(db, activity_id)
    _require_access(activity, user, db)
    return activity


def _meeting_for_user(
    db: Session, meeting_id: UUID, user: User
) -> tuple[ExtracurricularMeeting, Extracurricular]:
    meeting = db.get(ExtracurricularMeeting, meeting_id)
    if not meeting:
        raise HTTPException(status_code=404, detail="Pertemuan tidak ditemukan")
    activity = _activity(db, meeting.extracurricular_id)
    _require_access(activity, user, db)
    return meeting, activity


def _advisor_out(teacher: Teacher) -> ExtracurricularAdvisorOut:
    return ExtracurricularAdvisorOut(
        teacher_id=teacher.id,
        full_name=teacher.user.full_name,
        username=teacher.user.username,
        nip=teacher.nip,
        role=teacher.user.role,
        is_active=teacher.is_active and teacher.user.is_active,
    )


def _participant_query(db: Session, activity_id: UUID):
    return (
        db.query(ExtracurricularParticipant, Student, Rombel)
        .join(Student, Student.id == ExtracurricularParticipant.student_id)
        .outerjoin(Rombel, Rombel.id == Student.rombel_id)
        .filter(ExtracurricularParticipant.extracurricular_id == activity_id)
    )


def _participant_out(
    membership: ExtracurricularParticipant, student: Student, rombel: Rombel | None
) -> ExtracurricularParticipantOut:
    return ExtracurricularParticipantOut(
        student_id=student.id,
        full_name=student.full_name,
        nis=student.nis,
        nisn=student.nisn,
        rombel_name=rombel.name if rombel else None,
        is_active=membership.is_active,
    )


def _schedule_out(
    schedule: ExtracurricularSchedule,
    activity: Extracurricular,
    year: AcademicYear,
) -> ExtracurricularScheduleOut:
    return ExtracurricularScheduleOut(
        id=schedule.id,
        extracurricular_id=activity.id,
        extracurricular_name=activity.name,
        academic_year_id=year.id,
        academic_year_name=year.year_name,
        day_of_week=schedule.day_of_week,
        start_time=schedule.start_time,
        end_time=schedule.end_time,
        location=schedule.location,
        is_active=schedule.is_active,
    )


def _kbm_bookings(
    db: Session,
    teacher_id: UUID,
    year_id: UUID,
    day: int,
    start: time,
    end: time,
) -> list[ScheduleEvent]:
    return (
        db.query(ScheduleEvent)
        .filter(
            ScheduleEvent.teacher_id == teacher_id,
            ScheduleEvent.academic_year_id == year_id,
            ScheduleEvent.event_type == ScheduleEventType.KBM,
            ScheduleEvent.day_of_week == day,
            ScheduleEvent.start_time < end,
            ScheduleEvent.end_time > start,
        )
        .all()
    )


def _ekskul_bookings(
    db: Session,
    teacher_id: UUID,
    year_id: UUID,
    day: int,
    start: time,
    end: time,
    exclude_schedule_id: UUID | None = None,
) -> list[tuple[ExtracurricularSchedule, Extracurricular]]:
    query = (
        db.query(ExtracurricularSchedule, Extracurricular)
        .join(
            Extracurricular,
            Extracurricular.id == ExtracurricularSchedule.extracurricular_id,
        )
        .join(
            ExtracurricularAdvisor,
            ExtracurricularAdvisor.extracurricular_id == Extracurricular.id,
        )
        .filter(
            ExtracurricularAdvisor.teacher_id == teacher_id,
            Extracurricular.academic_year_id == year_id,
            ExtracurricularSchedule.day_of_week == day,
            ExtracurricularSchedule.is_active.is_(True),
            ExtracurricularSchedule.start_time < end,
            ExtracurricularSchedule.end_time > start,
        )
    )
    if exclude_schedule_id:
        query = query.filter(ExtracurricularSchedule.id != exclude_schedule_id)
    return query.all()


def _check_advisor_slot(
    db: Session,
    *,
    teacher_id: UUID,
    year_id: UUID,
    day: int,
    start: time,
    end: time,
    exclude_schedule_id: UUID | None = None,
) -> None:
    kbm = _kbm_bookings(db, teacher_id, year_id, day, start, end)
    if kbm:
        raise HTTPException(
            status_code=409,
            detail=(
                "Jadwal pembina bertabrakan dengan jadwal mapel "
                f"{kbm[0].title}"
            ),
        )
    ekskul = _ekskul_bookings(
        db,
        teacher_id,
        year_id,
        day,
        start,
        end,
        exclude_schedule_id=exclude_schedule_id,
    )
    if ekskul:
        raise HTTPException(
            status_code=409,
            detail=(
                "Jadwal pembina bertabrakan dengan jadwal ekstrakurikuler "
                f"{ekskul[0][1].name}"
            ),
        )


def _validate_schedule_conflicts(
    db: Session,
    activity: Extracurricular,
    *,
    day: int,
    start: time,
    end: time,
    is_active: bool,
    exclude_schedule_id: UUID | None = None,
) -> None:
    if start >= end:
        raise HTTPException(
            status_code=422, detail="Waktu selesai harus setelah waktu mulai"
        )
    if not is_active:
        return
    query = db.query(ExtracurricularSchedule).filter(
        ExtracurricularSchedule.extracurricular_id == activity.id,
        ExtracurricularSchedule.is_active.is_(True),
        ExtracurricularSchedule.day_of_week == day,
        ExtracurricularSchedule.start_time < end,
        ExtracurricularSchedule.end_time > start,
    )
    if exclude_schedule_id:
        query = query.filter(ExtracurricularSchedule.id != exclude_schedule_id)
    if query.first():
        raise HTTPException(
            status_code=409,
            detail="Jadwal ekstrakurikuler bertabrakan dengan slot lain kegiatan ini",
        )
    advisors = (
        db.query(ExtracurricularAdvisor.teacher_id)
        .filter(ExtracurricularAdvisor.extracurricular_id == activity.id)
        .all()
    )
    for (teacher_id,) in advisors:
        _check_advisor_slot(
            db,
            teacher_id=teacher_id,
            year_id=activity.academic_year_id,
            day=day,
            start=start,
            end=end,
            exclude_schedule_id=exclude_schedule_id,
        )


def _meeting_counts(
    db: Session, meeting_ids: list[UUID]
) -> dict[UUID, tuple[int, int]]:
    if not meeting_ids:
        return {}
    rows = (
        db.query(
            ExtracurricularAttendance.meeting_id,
            func.count(ExtracurricularAttendance.id),
            func.count(ExtracurricularAttendance.status),
        )
        .filter(ExtracurricularAttendance.meeting_id.in_(meeting_ids))
        .group_by(ExtracurricularAttendance.meeting_id)
        .all()
    )
    return {meeting_id: (int(total), int(recorded)) for meeting_id, total, recorded in rows}


def _meeting_summary(
    meeting: ExtracurricularMeeting, total: int, recorded: int
) -> ExtracurricularMeetingSummary:
    return ExtracurricularMeetingSummary(
        id=meeting.id,
        extracurricular_id=meeting.extracurricular_id,
        schedule_id=meeting.schedule_id,
        meeting_date=meeting.meeting_date,
        start_time=meeting.start_time,
        end_time=meeting.end_time,
        total_students=total,
        recorded_students=recorded,
    )


def _meeting_detail(db: Session, meeting: ExtracurricularMeeting) -> ExtracurricularMeetingOut:
    rows = (
        db.query(ExtracurricularAttendance, Student, Rombel)
        .join(Student, Student.id == ExtracurricularAttendance.student_id)
        .outerjoin(Rombel, Rombel.id == Student.rombel_id)
        .filter(ExtracurricularAttendance.meeting_id == meeting.id)
        .order_by(Student.full_name, Student.id)
        .all()
    )
    attendance = [
        ExtracurricularAttendanceOut(
            student_id=student.id,
            full_name=student.full_name,
            nisn=student.nisn,
            rombel_name=rombel.name if rombel else None,
            status=row.status,
            note=row.note,
            recorded_at=row.recorded_at if row.status is not None else None,
        )
        for row, student, rombel in rows
    ]
    return ExtracurricularMeetingOut(
        id=meeting.id,
        extracurricular_id=meeting.extracurricular_id,
        schedule_id=meeting.schedule_id,
        meeting_date=meeting.meeting_date,
        start_time=meeting.start_time,
        end_time=meeting.end_time,
        total_students=len(rows),
        recorded_students=sum(1 for row, _, _ in rows if row.status is not None),
        attendance=attendance,
    )


# --- Admin: pembina ---------------------------------------------------------


@router.get(
    "/{activity_id}/advisors", response_model=list[ExtracurricularAdvisorOut]
)
def list_advisors(
    activity_id: UUID,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    _activity(db, activity_id)
    teachers = (
        db.query(Teacher)
        .join(ExtracurricularAdvisor, ExtracurricularAdvisor.teacher_id == Teacher.id)
        .join(User, User.id == Teacher.user_id)
        .options(joinedload(Teacher.user))
        .filter(ExtracurricularAdvisor.extracurricular_id == activity_id)
        .order_by(User.full_name)
        .all()
    )
    return [_advisor_out(teacher) for teacher in teachers]


@router.post(
    "/{activity_id}/advisors",
    response_model=ExtracurricularAdvisorOut,
    status_code=201,
)
def add_advisor(
    activity_id: UUID,
    payload: ExtracurricularAdvisorCreate,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    activity = _activity(db, activity_id)
    teacher = db.get(Teacher, payload.teacher_id)
    if not teacher or not teacher.is_active:
        raise HTTPException(status_code=422, detail="Guru aktif tidak ditemukan")
    user = db.get(User, teacher.user_id)
    if not user or not user.is_active or user.role not in TEACHER_ROLES:
        raise HTTPException(
            status_code=422,
            detail="Akun guru harus aktif dengan role Guru atau Guru Ekskul",
        )
    duplicate = (
        db.query(ExtracurricularAdvisor)
        .filter(
            ExtracurricularAdvisor.extracurricular_id == activity.id,
            ExtracurricularAdvisor.teacher_id == teacher.id,
        )
        .first()
    )
    if duplicate:
        raise HTTPException(status_code=409, detail="Guru sudah menjadi pembina")
    schedules = (
        db.query(ExtracurricularSchedule)
        .filter(
            ExtracurricularSchedule.extracurricular_id == activity.id,
            ExtracurricularSchedule.is_active.is_(True),
        )
        .all()
    )
    for slot in schedules:
        _check_advisor_slot(
            db,
            teacher_id=teacher.id,
            year_id=activity.academic_year_id,
            day=slot.day_of_week,
            start=slot.start_time,
            end=slot.end_time,
        )
    db.add(
        ExtracurricularAdvisor(
            extracurricular_id=activity.id,
            teacher_id=teacher.id,
            created_at=_now(),
        )
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Guru sudah menjadi pembina")
    return _advisor_out(teacher)


@router.delete("/{activity_id}/advisors/{teacher_id}", status_code=204)
def remove_advisor(
    activity_id: UUID,
    teacher_id: UUID,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    _activity(db, activity_id)
    assignment = (
        db.query(ExtracurricularAdvisor)
        .filter(
            ExtracurricularAdvisor.extracurricular_id == activity_id,
            ExtracurricularAdvisor.teacher_id == teacher_id,
        )
        .first()
    )
    if not assignment:
        raise HTTPException(status_code=404, detail="Pembina tidak ditemukan")
    db.delete(assignment)
    db.commit()


# --- Admin: peserta ---------------------------------------------------------


@router.get(
    "/{activity_id}/participants",
    response_model=list[ExtracurricularParticipantOut],
)
def list_participants(
    activity_id: UUID,
    q: str | None = Query(default=None, max_length=100),
    is_active: bool | None = None,
    current: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    _activity_for_user(db, activity_id, current)
    query = _participant_query(db, activity_id)
    if is_active is not None:
        query = query.filter(ExtracurricularParticipant.is_active.is_(is_active))
    if q and (search := q.strip()):
        query = query.filter(
            or_(
                Student.full_name.ilike(f"%{search}%"),
                Student.nis.ilike(f"%{search}%"),
                Student.nisn.ilike(f"%{search}%"),
            )
        )
    rows = query.order_by(Student.full_name, Student.id).all()
    return [
        _participant_out(membership, student, rombel)
        for membership, student, rombel in rows
    ]


@router.get(
    "/{activity_id}/student-candidates",
    response_model=list[ExtracurricularStudentCandidateOut],
)
def list_student_candidates(
    activity_id: UUID,
    q: str | None = Query(default=None, max_length=100),
    rombel_id: UUID | None = None,
    limit: int = Query(default=50, ge=1, le=100),
    current: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    activity = _activity_for_user(db, activity_id, current)
    member_students = db.query(ExtracurricularParticipant.student_id).filter(
        ExtracurricularParticipant.extracurricular_id == activity.id
    )
    query = (
        db.query(Student, Rombel)
        .outerjoin(Rombel, Rombel.id == Student.rombel_id)
        .filter(
            Student.is_active.is_(True),
            ~Student.id.in_(member_students),
        )
    )
    if rombel_id:
        query = query.filter(Student.rombel_id == rombel_id)
    if q and (search := q.strip()):
        query = query.filter(
            or_(
                Student.full_name.ilike(f"%{search}%"),
                Student.nis.ilike(f"%{search}%"),
                Student.nisn.ilike(f"%{search}%"),
            )
        )
    rows = query.order_by(Student.full_name, Student.id).limit(limit).all()
    return [
        ExtracurricularStudentCandidateOut(
            student_id=student.id,
            full_name=student.full_name,
            nis=student.nis,
            nisn=student.nisn,
            rombel_id=student.rombel_id,
            rombel_name=rombel.name if rombel else None,
        )
        for student, rombel in rows
    ]


@router.post(
    "/{activity_id}/participants",
    response_model=list[ExtracurricularParticipantOut],
    status_code=201,
)
def add_participants(
    activity_id: UUID,
    payload: ExtracurricularParticipantsAdd,
    current: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    _activity_for_user(db, activity_id, current)
    students = (
        db.query(Student)
        .filter(Student.id.in_(payload.student_ids), Student.is_active.is_(True))
        .all()
    )
    found = {student.id for student in students}
    if len(found) != len(payload.student_ids):
        raise HTTPException(
            status_code=422,
            detail="Ada siswa yang tidak ditemukan atau tidak aktif",
        )
    existing = {
        row.student_id: row
        for row in db.query(ExtracurricularParticipant)
        .filter(
            ExtracurricularParticipant.extracurricular_id == activity_id,
            ExtracurricularParticipant.student_id.in_(payload.student_ids),
        )
        .all()
    }
    now = _now()
    for student_id in payload.student_ids:
        membership = existing.get(student_id)
        if membership:
            if not membership.is_active:
                membership.is_active = True
                membership.updated_at = now
            continue
        db.add(
            ExtracurricularParticipant(
                extracurricular_id=activity_id,
                student_id=student_id,
                is_active=True,
                created_at=now,
                updated_at=now,
            )
        )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Peserta sudah terdaftar")
    rows = (
        _participant_query(db, activity_id)
        .filter(ExtracurricularParticipant.is_active.is_(True))
        .order_by(Student.full_name, Student.id)
        .all()
    )
    return [
        _participant_out(membership, student, rombel)
        for membership, student, rombel in rows
    ]


@router.delete("/{activity_id}/participants/{student_id}", status_code=204)
def remove_participant(
    activity_id: UUID,
    student_id: UUID,
    current: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    _activity_for_user(db, activity_id, current)
    membership = (
        db.query(ExtracurricularParticipant)
        .filter(
            ExtracurricularParticipant.extracurricular_id == activity_id,
            ExtracurricularParticipant.student_id == student_id,
        )
        .first()
    )
    if not membership:
        raise HTTPException(status_code=404, detail="Peserta tidak ditemukan")
    if membership.is_active:
        membership.is_active = False
        membership.updated_at = _now()
        db.commit()


# --- Admin: jadwal ----------------------------------------------------------


@router.get("/schedules", response_model=list[ExtracurricularScheduleOut])
def list_schedules(
    academic_year_id: UUID | None = None,
    extracurricular_id: UUID | None = None,
    current: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    if current.role not in MANAGER_ROLES:
        raise HTTPException(status_code=403, detail="Akses ekstrakurikuler diperlukan")
    query = (
        db.query(
            ExtracurricularSchedule, Extracurricular, AcademicYear
        )
        .join(
            Extracurricular,
            Extracurricular.id == ExtracurricularSchedule.extracurricular_id,
        )
        .join(AcademicYear, AcademicYear.id == Extracurricular.academic_year_id)
    )
    if current.role != Role.ADMIN:
        teacher = _teacher_for(current, db)
        if not teacher:
            return []
        query = query.join(
            ExtracurricularAdvisor,
            ExtracurricularAdvisor.extracurricular_id == Extracurricular.id,
        ).filter(ExtracurricularAdvisor.teacher_id == teacher.id)
    if academic_year_id:
        query = query.filter(Extracurricular.academic_year_id == academic_year_id)
    if extracurricular_id:
        query = query.filter(ExtracurricularSchedule.extracurricular_id == extracurricular_id)
    rows = query.order_by(
        ExtracurricularSchedule.day_of_week,
        ExtracurricularSchedule.start_time,
        Extracurricular.name,
    ).all()
    return [
        _schedule_out(schedule, activity, year)
        for schedule, activity, year in rows
    ]


@router.post("/schedules", response_model=ExtracurricularScheduleOut, status_code=201)
def create_schedule(
    payload: ExtracurricularScheduleCreate,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    activity = _activity(db, payload.extracurricular_id)
    _validate_schedule_conflicts(
        db,
        activity,
        day=payload.day_of_week,
        start=payload.start_time,
        end=payload.end_time,
        is_active=payload.is_active,
    )
    now = _now()
    schedule = ExtracurricularSchedule(
        extracurricular_id=activity.id,
        day_of_week=payload.day_of_week,
        start_time=payload.start_time,
        end_time=payload.end_time,
        location=_clean(payload.location),
        is_active=payload.is_active,
        created_at=now,
        updated_at=now,
    )
    db.add(schedule)
    db.commit()
    db.refresh(schedule)
    year = db.get(AcademicYear, activity.academic_year_id)
    return _schedule_out(schedule, activity, year)


@router.put("/schedules/{schedule_id}", response_model=ExtracurricularScheduleOut)
def update_schedule(
    schedule_id: UUID,
    payload: ExtracurricularScheduleUpdate,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    schedule = db.get(ExtracurricularSchedule, schedule_id)
    if not schedule:
        raise HTTPException(status_code=404, detail="Jadwal tidak ditemukan")
    activity = _activity(db, schedule.extracurricular_id)
    values = payload.model_dump(exclude_unset=True)
    day = values.get("day_of_week", schedule.day_of_week)
    start = values.get("start_time", schedule.start_time)
    end = values.get("end_time", schedule.end_time)
    is_active = values.get("is_active", schedule.is_active)
    _validate_schedule_conflicts(
        db,
        activity,
        day=day,
        start=start,
        end=end,
        is_active=is_active,
        exclude_schedule_id=schedule.id,
    )
    for key, value in values.items():
        if key == "location":
            value = _clean(value)
        setattr(schedule, key, value)
    schedule.updated_at = _now()
    db.commit()
    db.refresh(schedule)
    year = db.get(AcademicYear, activity.academic_year_id)
    return _schedule_out(schedule, activity, year)


@router.delete("/schedules/{schedule_id}", status_code=204)
def delete_schedule(
    schedule_id: UUID,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    schedule = db.get(ExtracurricularSchedule, schedule_id)
    if not schedule:
        raise HTTPException(status_code=404, detail="Jadwal tidak ditemukan")
    # Pertemuan tetap menjadi riwayat; hanya tautan jadwal asalnya yang dilepas.
    db.query(ExtracurricularMeeting).filter(
        ExtracurricularMeeting.schedule_id == schedule.id
    ).update({ExtracurricularMeeting.schedule_id: None}, synchronize_session=False)
    db.delete(schedule)
    db.commit()


# --- Ruang kerja guru -------------------------------------------------------


@router.get("/mine", response_model=list[ExtracurricularWorkspaceItem])
def my_activities(
    academic_year_id: UUID | None = None,
    current: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    if current.role not in MANAGER_ROLES:
        raise HTTPException(status_code=403, detail="Akses ekstrakurikuler diperlukan")
    query = (
        db.query(Extracurricular, AcademicYear)
        .join(AcademicYear, AcademicYear.id == Extracurricular.academic_year_id)
        .order_by(
            AcademicYear.is_active.desc(),
            AcademicYear.year_name.desc(),
            Extracurricular.sort_order,
            Extracurricular.name,
        )
    )
    if current.role != Role.ADMIN:
        teacher = _teacher_for(current, db)
        if not teacher:
            return []
        query = query.join(
            ExtracurricularAdvisor,
            ExtracurricularAdvisor.extracurricular_id == Extracurricular.id,
        ).filter(ExtracurricularAdvisor.teacher_id == teacher.id)
    if academic_year_id:
        query = query.filter(Extracurricular.academic_year_id == academic_year_id)
    rows = query.all()
    items: list[ExtracurricularWorkspaceItem] = []
    for activity, year in rows:
        total = (
            db.query(func.count(ExtracurricularParticipant.id))
            .filter(ExtracurricularParticipant.extracurricular_id == activity.id)
            .scalar()
            or 0
        )
        active = (
            db.query(func.count(ExtracurricularParticipant.id))
            .filter(
                ExtracurricularParticipant.extracurricular_id == activity.id,
                ExtracurricularParticipant.is_active.is_(True),
            )
            .scalar()
            or 0
        )
        schedules = (
            db.query(func.count(ExtracurricularSchedule.id))
            .filter(
                ExtracurricularSchedule.extracurricular_id == activity.id,
                ExtracurricularSchedule.is_active.is_(True),
            )
            .scalar()
            or 0
        )
        items.append(
            ExtracurricularWorkspaceItem(
                id=activity.id,
                name=activity.name,
                academic_year_id=year.id,
                academic_year_name=year.year_name,
                academic_year_active=year.is_active,
                is_active=activity.is_active,
                participant_count=int(total),
                active_participant_count=int(active),
                schedule_count=int(schedules),
            )
        )
    return items


@router.get("/{activity_id}/meetings", response_model=list[ExtracurricularMeetingSummary])
def list_meetings(
    activity_id: UUID,
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    current: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    activity = _activity_for_user(db, activity_id, current)
    if date_from and date_to and date_from > date_to:
        raise HTTPException(
            status_code=422, detail="Tanggal akhir tidak boleh sebelum tanggal mulai"
        )
    query = db.query(ExtracurricularMeeting).filter(
        ExtracurricularMeeting.extracurricular_id == activity.id
    )
    if date_from:
        query = query.filter(ExtracurricularMeeting.meeting_date >= date_from)
    if date_to:
        query = query.filter(ExtracurricularMeeting.meeting_date <= date_to)
    meetings = query.order_by(
        ExtracurricularMeeting.meeting_date.desc(),
        ExtracurricularMeeting.start_time.desc(),
    ).all()
    counts = _meeting_counts(db, [meeting.id for meeting in meetings])
    return [
        _meeting_summary(meeting, *counts.get(meeting.id, (0, 0)))
        for meeting in meetings
    ]


@router.post(
    "/{activity_id}/meetings",
    response_model=ExtracurricularMeetingOut,
    status_code=201,
)
def create_meeting(
    activity_id: UUID,
    payload: ExtracurricularMeetingCreate,
    current: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    activity = _activity_for_user(db, activity_id, current)
    if not activity.is_active:
        raise HTTPException(
            status_code=422, detail="Kegiatan nonaktif tidak menerima pertemuan baru"
        )
    if payload.meeting_date > local_today():
        raise HTTPException(
            status_code=422, detail="Absensi tidak dapat dibuat untuk tanggal yang akan datang"
        )
    schedule = None
    if payload.schedule_id:
        schedule = db.get(ExtracurricularSchedule, payload.schedule_id)
        if (
            not schedule
            or schedule.extracurricular_id != activity.id
            or not schedule.is_active
        ):
            raise HTTPException(
                status_code=422, detail="Jadwal ekstrakurikuler tidak aktif atau tidak ditemukan"
            )
        if schedule.day_of_week != payload.meeting_date.weekday():
            raise HTTPException(
                status_code=422,
                detail="Tanggal pertemuan tidak sesuai dengan hari pada jadwal yang dipilih",
            )
        start_time = schedule.start_time
        end_time = schedule.end_time
    else:
        if payload.start_time is None or payload.end_time is None:
            raise HTTPException(
                status_code=422,
                detail="Waktu mulai dan selesai wajib diisi untuk pertemuan tambahan",
            )
        start_time = payload.start_time
        end_time = payload.end_time
    if start_time >= end_time:
        raise HTTPException(
            status_code=422, detail="Waktu selesai harus setelah waktu mulai"
        )
    duplicate = (
        db.query(ExtracurricularMeeting)
        .filter(
            ExtracurricularMeeting.extracurricular_id == activity.id,
            ExtracurricularMeeting.meeting_date == payload.meeting_date,
            ExtracurricularMeeting.start_time == start_time,
        )
        .first()
    )
    if duplicate:
        raise HTTPException(
            status_code=409,
            detail="Pertemuan pada tanggal dan jam tersebut sudah ada",
        )
    participants = (
        db.query(ExtracurricularParticipant.student_id)
        .filter(
            ExtracurricularParticipant.extracurricular_id == activity.id,
            ExtracurricularParticipant.is_active.is_(True),
        )
        .all()
    )
    if not participants:
        raise HTTPException(
            status_code=422, detail="Belum ada peserta aktif untuk kegiatan ini"
        )
    now = _now()
    meeting = ExtracurricularMeeting(
        extracurricular_id=activity.id,
        schedule_id=schedule.id if schedule else None,
        meeting_date=payload.meeting_date,
        start_time=start_time,
        end_time=end_time,
        created_by=current.id,
        created_at=now,
    )
    db.add(meeting)
    db.flush()
    for (student_id,) in participants:
        db.add(
            ExtracurricularAttendance(
                meeting_id=meeting.id,
                student_id=student_id,
                status=None,
                note=None,
                recorded_by=None,
                recorded_at=None,
                updated_at=now,
            )
        )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Pertemuan pada tanggal dan jam tersebut sudah ada",
        )
    db.refresh(meeting)
    return _meeting_detail(db, meeting)


@router.get("/meetings/{meeting_id}", response_model=ExtracurricularMeetingOut)
def get_meeting(
    meeting_id: UUID,
    current: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    meeting, _ = _meeting_for_user(db, meeting_id, current)
    return _meeting_detail(db, meeting)


@router.put(
    "/meetings/{meeting_id}/attendance",
    response_model=ExtracurricularMeetingOut,
)
def save_attendance(
    meeting_id: UUID,
    payload: ExtracurricularAttendanceUpdate,
    current: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    meeting, _ = _meeting_for_user(db, meeting_id, current)
    rows = {
        row.student_id: row
        for row in db.query(ExtracurricularAttendance)
        .filter(ExtracurricularAttendance.meeting_id == meeting.id)
        .all()
    }
    unknown = [
        entry.student_id
        for entry in payload.entries
        if entry.student_id not in rows
    ]
    if unknown:
        raise HTTPException(
            status_code=422,
            detail="Ada siswa yang bukan peserta pertemuan ini",
        )
    now = _now()
    for entry in payload.entries:
        row = rows[entry.student_id]
        row.status = entry.status
        row.note = _clean(entry.note)
        row.recorded_by = current.id
        row.recorded_at = now if entry.status is not None else None
        row.updated_at = now
    db.commit()
    return _meeting_detail(db, meeting)


@router.delete("/meetings/{meeting_id}", status_code=204)
def delete_meeting(
    meeting_id: UUID,
    current: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    meeting, _ = _meeting_for_user(db, meeting_id, current)
    recorded = (
        db.query(ExtracurricularAttendance)
        .filter(
            ExtracurricularAttendance.meeting_id == meeting.id,
            or_(
                ExtracurricularAttendance.status.is_not(None),
                ExtracurricularAttendance.note.is_not(None),
            ),
        )
        .first()
    )
    if recorded:
        raise HTTPException(
            status_code=409,
            detail="Pertemuan yang sudah memiliki catatan kehadiran tidak dapat dihapus",
        )
    db.query(ExtracurricularAttendance).filter(
        ExtracurricularAttendance.meeting_id == meeting.id
    ).delete(synchronize_session=False)
    db.delete(meeting)
    db.commit()


# --- Nilai ------------------------------------------------------------------


def _grade_lock_students(
    db: Session, activity: Extracurricular, semester: Semester, student_ids: list[UUID]
) -> set[UUID]:
    if not student_ids:
        return set()
    return {
        student_id
        for (student_id,) in db.query(ReportCard.student_id)
        .filter(
            ReportCard.academic_year_id == activity.academic_year_id,
            ReportCard.semester == semester,
            ReportCard.student_id.in_(student_ids),
            ReportCard.status == ReportStatus.FINAL,
        )
        .all()
    }


def _grades_out(
    db: Session, activity: Extracurricular, semester: Semester
) -> ExtracurricularGradesOut:
    rows = (
        db.query(ExtracurricularParticipant, Student, Rombel)
        .join(Student, Student.id == ExtracurricularParticipant.student_id)
        .outerjoin(Rombel, Rombel.id == Student.rombel_id)
        .filter(ExtracurricularParticipant.extracurricular_id == activity.id)
        .order_by(Student.full_name, Student.id)
        .all()
    )
    student_ids = [student.id for _, student, _ in rows]
    grades = {
        grade.student_id: grade
        for grade in db.query(ExtracurricularGrade)
        .filter(
            ExtracurricularGrade.extracurricular_id == activity.id,
            ExtracurricularGrade.semester == semester,
        )
        .all()
    }
    locked = _grade_lock_students(db, activity, semester, student_ids)
    return ExtracurricularGradesOut(
        extracurricular_id=activity.id,
        semester=semester,
        items=[
            ExtracurricularGradeOut(
                student_id=student.id,
                full_name=student.full_name,
                nisn=student.nisn,
                rombel_name=rombel.name if rombel else None,
                is_active=membership.is_active,
                score=grades[student.id].score if student.id in grades else None,
                description=(
                    grades[student.id].description if student.id in grades else None
                ),
                locked=student.id in locked,
            )
            for membership, student, rombel in rows
        ],
    )


@router.get("/{activity_id}/grades", response_model=ExtracurricularGradesOut)
def list_grades(
    activity_id: UUID,
    semester: Semester,
    current: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    activity = _activity_for_user(db, activity_id, current)
    return _grades_out(db, activity, semester)


@router.put("/{activity_id}/grades", response_model=ExtracurricularGradesOut)
def save_grades(
    activity_id: UUID,
    semester: Semester,
    payload: ExtracurricularGradesUpdate,
    current: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    activity = _activity_for_user(db, activity_id, current)
    members = {
        membership.student_id: membership
        for membership in db.query(ExtracurricularParticipant)
        .filter(ExtracurricularParticipant.extracurricular_id == activity.id)
        .all()
    }
    unknown = [item.student_id for item in payload.items if item.student_id not in members]
    if unknown:
        raise HTTPException(
            status_code=422,
            detail="Ada siswa yang bukan peserta ekstrakurikuler ini",
        )
    locked = _grade_lock_students(
        db, activity, semester, [item.student_id for item in payload.items]
    )
    if locked:
        names = {
            student_id: full_name
            for student_id, full_name in db.query(Student.id, Student.full_name)
            .filter(Student.id.in_(locked))
            .all()
        }
        raise HTTPException(
            status_code=409,
            detail=(
                "Nilai terkunci karena rapor sudah final untuk: "
                + ", ".join(sorted(names.values()))
            ),
        )
    existing = {
        grade.student_id: grade
        for grade in db.query(ExtracurricularGrade)
        .filter(
            ExtracurricularGrade.extracurricular_id == activity.id,
            ExtracurricularGrade.semester == semester,
            ExtracurricularGrade.student_id.in_(
                [item.student_id for item in payload.items]
            ),
        )
        .all()
    }
    now = _now()
    for item in payload.items:
        grade = existing.get(item.student_id)
        score = _clean(item.score)
        description = _clean(item.description)
        if grade is None:
            if score is None and description is None:
                continue
            grade = ExtracurricularGrade(
                extracurricular_id=activity.id,
                student_id=item.student_id,
                semester=semester,
                created_at=now,
            )
            db.add(grade)
        grade.score = score
        grade.description = description
        grade.updated_by = current.id
        grade.updated_at = now
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Nilai baru saja diubah pengguna lain. Muat ulang lalu coba lagi.",
        )
    return _grades_out(db, activity, semester)
