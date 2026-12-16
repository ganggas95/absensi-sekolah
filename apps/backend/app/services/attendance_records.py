"""Shared KBM attendance recording used by QR/NISN and face verification.

The logic was extracted from the daily-record route so both input paths apply
exactly the same session validation, late rule, and idempotency handling.
"""

from datetime import date, datetime, timedelta, timezone
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import (
    AcademicYear,
    AttendanceSession,
    AttendanceStatus,
    DailyAttendance,
    Role,
    ScheduleEvent,
    ScheduleEventType,
    Student,
    Teacher,
    User,
)

ATTENDANCE_TIMEZONE = ZoneInfo("Asia/Makassar")


def local_today(now: datetime | None = None) -> date:
    moment = now or datetime.now(timezone.utc)
    return moment.astimezone(ATTENDANCE_TIMEZONE).date()


def get_kbm_schedule(db: Session, schedule_event_id: UUID, day: date) -> ScheduleEvent:
    schedule = db.get(ScheduleEvent, schedule_event_id)
    if (
        not schedule
        or schedule.event_type != ScheduleEventType.KBM
        or schedule.day_of_week != day.weekday()
        or not db.query(AcademicYear)
        .filter(
            AcademicYear.id == schedule.academic_year_id,
            AcademicYear.is_active.is_(True),
        )
        .first()
    ):
        raise HTTPException(status_code=422, detail="Jadwal tidak aktif untuk hari ini")
    return schedule


def require_schedule_teacher(
    schedule: ScheduleEvent | None, user: User, db: Session
) -> None:
    if user.role == Role.ADMIN:
        return
    if user.role != Role.GURU:
        raise HTTPException(status_code=403, detail="Akses Guru diperlukan")
    if schedule is None:
        raise HTTPException(status_code=404, detail="Jadwal tidak ditemukan")
    teacher = (
        db.query(Teacher)
        .filter(
            Teacher.user_id == user.id,
            Teacher.id == schedule.teacher_id,
            Teacher.is_active.is_(True),
        )
        .first()
    )
    if not teacher:
        raise HTTPException(
            status_code=403, detail="Jadwal ini bukan jadwal mengajar Anda"
        )


def get_open_session_for_today(
    db: Session,
    session_id: UUID,
    user: User,
    now: datetime | None = None,
) -> tuple[AttendanceSession, ScheduleEvent]:
    """Load an open KBM session that belongs to today and is accessible by user."""

    moment = now or datetime.now(timezone.utc)
    session = db.get(AttendanceSession, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Sesi absensi tidak ditemukan")
    if session.session_date != local_today(moment):
        raise HTTPException(status_code=422, detail="Sesi absensi sudah tidak berlaku")
    if session.closed_at is not None:
        raise HTTPException(status_code=422, detail="Sesi absensi sudah ditutup")
    schedule = get_kbm_schedule(db, session.schedule_event_id, session.session_date)
    require_schedule_teacher(schedule, user, db)
    return session, schedule


def record_student(
    db: Session,
    session: AttendanceSession,
    schedule: ScheduleEvent,
    student: Student,
    *,
    check_in: bool = True,
    status: AttendanceStatus | None = None,
    notes: str | None = None,
    now: datetime | None = None,
    source: str | None = None,
    similarity: float | None = None,
    commit: bool = True,
) -> tuple[DailyAttendance, bool]:
    """Create or update the attendance record of one student in a session.

    Returns ``(record, already_recorded)``. ``already_recorded`` is true when a
    repeated check-in finds an existing check-in time, including the race where
    a concurrent request inserted the record first.
    """

    if not student or not student.is_active:
        raise HTTPException(
            status_code=404, detail="Siswa tidak ditemukan atau tidak aktif"
        )
    if student.rombel_id not in schedule.rombel_ids:
        raise HTTPException(
            status_code=422, detail="Siswa bukan peserta pada rombel jadwal ini"
        )

    now = now or datetime.now(timezone.utc)
    local_now = now.astimezone(ATTENDANCE_TIMEZONE)
    attendance_date = session.session_date
    record_filter = (
        DailyAttendance.student_id == student.id,
        DailyAttendance.schedule_event_id == schedule.id,
        DailyAttendance.date == attendance_date,
    )
    record = db.query(DailyAttendance).filter(*record_filter).first()
    if check_in:
        if record and record.check_in_time:
            return record, True
        late_threshold = datetime.combine(
            attendance_date, schedule.start_time
        ) + timedelta(minutes=get_settings().student_late_tolerance_minutes)
        status_value = (
            AttendanceStatus.TERLAMBAT
            if local_now.replace(tzinfo=None) > late_threshold
            else AttendanceStatus.HADIR
        )
    else:
        status_value = status or AttendanceStatus.HADIR

    if not record:
        record = DailyAttendance(
            student_id=student.id,
            schedule_event_id=schedule.id,
            date=attendance_date,
            status=status_value,
            notes=notes,
        )
        db.add(record)
    else:
        record.status = status_value
        if notes is not None:
            record.notes = notes
    if check_in:
        record.check_in_time = now
    else:
        record.check_out_time = now
    if source is not None:
        record.recording_source = source
    if similarity is not None:
        record.face_similarity = similarity
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.query(DailyAttendance).filter(*record_filter).first()
        if existing:
            return existing, True
        raise
    db.refresh(record)
    return record, False
