from datetime import date, datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db import get_db
from app.deps import require_admin_or_guru
from app.models import (
    AcademicTerm,
    AttendanceConfig,
    AttendanceSession,
    AttendanceStatus,
    AcademicYear,
    DailyAttendance,
    EventAttendance,
    ReportCard,
    ReportStatus,
    Role,
    Rombel,
    ScheduleEvent,
    ScheduleEventType,
    SessionDailyGrade,
    Student,
    Subject,
    Teacher,
    User,
)
from app.schemas import (
    ActiveScheduleSummary,
    AttendanceConfigOut,
    AttendanceSessionOpen,
    AttendanceSessionOut,
    BulkFaceRecordOut,
    BulkFaceRecordRequest,
    BulkFaceVerifyOut,
    DailyOut,
    DailyRecord,
    EventAttendanceOut,
    EventAttendanceRecord,
    FaceVerifyOut,
    ScheduleAttendanceStat,
    ScheduleEventOut,
    SessionDailyGradeBatch,
    SessionDailyGradeStudent,
    SessionDailyGradesOut,
    SessionDailyGradesSaved,
    SessionMaterialUpdate,
    StudentAttendanceStat,
    TeacherDashboardStatsOut,
)
from app.services.attendance_records import (
    ATTENDANCE_TIMEZONE,
    get_kbm_schedule,
    get_open_session_for_today,
    local_today,
    record_student,
    require_schedule_teacher,
)
from app.services.face_attendance import (
    record_session_faces_bulk,
    verify_session_face,
    verify_session_faces_bulk,
)
from app.services.face_uploads import read_face_upload

router = APIRouter(prefix="/api/v1/attendance")


@router.get("/config", response_model=AttendanceConfigOut)
def get_attendance_config(
    _: User = Depends(require_admin_or_guru), db: Session = Depends(get_db)
):
    config = (
        db.query(AttendanceConfig).filter(AttendanceConfig.is_active.is_(True)).first()
    )
    if not config:
        raise HTTPException(
            status_code=404, detail="Konfigurasi waktu absensi belum tersedia"
        )
    return config


@router.get("/daily/schedules", response_model=list[ScheduleEventOut])
def list_daily_schedules(
    current: User = Depends(require_admin_or_guru), db: Session = Depends(get_db)
):
    today = datetime.now(ATTENDANCE_TIMEZONE).date()
    query = (
        db.query(ScheduleEvent)
        .join(AcademicYear, ScheduleEvent.academic_year_id == AcademicYear.id)
        .filter(
            ScheduleEvent.event_type == ScheduleEventType.KBM,
            ScheduleEvent.day_of_week == today.weekday(),
            AcademicYear.is_active.is_(True),
        )
    )
    if current.role == Role.GURU:
        teacher = (
            db.query(Teacher)
            .filter(
                Teacher.user_id == current.id,
                Teacher.is_active.is_(True),
            )
            .first()
        )
        if not teacher:
            return []
        query = query.filter(ScheduleEvent.teacher_id == teacher.id)
    return query.order_by(ScheduleEvent.start_time).all()


def _local_today() -> date:
    return local_today()


def _session_out(db: Session, session: AttendanceSession) -> AttendanceSessionOut:
    opener = db.get(User, session.opened_by) if session.opened_by else None
    material_actor = (
        db.get(User, session.material_updated_by)
        if session.material_updated_by
        else None
    )
    return AttendanceSessionOut(
        id=session.id,
        schedule_event_id=session.schedule_event_id,
        session_date=session.session_date,
        opened_by=session.opened_by,
        opened_by_name=opener.full_name if opener else None,
        opened_at=session.opened_at,
        closed_by=session.closed_by,
        closed_at=session.closed_at,
        is_open=session.closed_at is None,
        material=session.material,
        material_updated_by_name=material_actor.full_name if material_actor else None,
        material_updated_at=session.material_updated_at,
    )


@router.post("/daily/sessions/open", response_model=AttendanceSessionOut)
def open_daily_session(
    payload: AttendanceSessionOpen,
    user: User = Depends(require_admin_or_guru),
    db: Session = Depends(get_db),
):
    """Open (or reopen) the attendance session of a KBM schedule for today.

    The session is persisted and unique per schedule and date, so a page
    reload, another teacher, or the next schedule on the same day can never
    continue the previous teacher's attendance scope.
    """

    today = _local_today()
    schedule = get_kbm_schedule(db, payload.schedule_event_id, today)
    require_schedule_teacher(schedule, user, db)
    session = (
        db.query(AttendanceSession)
        .filter(
            AttendanceSession.schedule_event_id == schedule.id,
            AttendanceSession.session_date == today,
        )
        .first()
    )
    if session:
        if session.closed_at is not None:
            session.closed_at = None
            session.closed_by = None
            db.commit()
            db.refresh(session)
    else:
        session = AttendanceSession(
            schedule_event_id=schedule.id,
            session_date=today,
            opened_by=user.id,
        )
        db.add(session)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            session = (
                db.query(AttendanceSession)
                .filter(
                    AttendanceSession.schedule_event_id == schedule.id,
                    AttendanceSession.session_date == today,
                )
                .first()
            )
            if not session:
                raise
        else:
            db.refresh(session)
    return _session_out(db, session)


@router.get("/daily/sessions", response_model=list[AttendanceSessionOut])
def list_daily_sessions(
    attendance_date: date | None = None,
    schedule_event_id: UUID | None = None,
    current: User = Depends(require_admin_or_guru),
    db: Session = Depends(get_db),
):
    query = db.query(AttendanceSession).filter(
        AttendanceSession.session_date == (attendance_date or _local_today())
    )
    if schedule_event_id:
        query = query.filter(AttendanceSession.schedule_event_id == schedule_event_id)
    if current.role == Role.GURU:
        teacher = (
            db.query(Teacher)
            .filter(Teacher.user_id == current.id, Teacher.is_active.is_(True))
            .first()
        )
        if not teacher:
            return []
        teacher_schedules = db.query(ScheduleEvent.id).filter(
            ScheduleEvent.teacher_id == teacher.id
        )
        query = query.filter(AttendanceSession.schedule_event_id.in_(teacher_schedules))
    return [
        _session_out(db, session)
        for session in query.order_by(AttendanceSession.opened_at).all()
    ]


@router.post("/daily/sessions/{session_id}/close", response_model=AttendanceSessionOut)
def close_daily_session(
    session_id: UUID,
    user: User = Depends(require_admin_or_guru),
    db: Session = Depends(get_db),
):
    session = db.get(AttendanceSession, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Sesi absensi tidak ditemukan")
    schedule = db.get(ScheduleEvent, session.schedule_event_id)
    require_schedule_teacher(schedule, user, db)
    if session.closed_at is None:
        session.closed_at = datetime.now(timezone.utc)
        session.closed_by = user.id
        db.commit()
        db.refresh(session)
    return _session_out(db, session)


@router.post("/daily/record", response_model=DailyOut)
def record_daily(
    payload: DailyRecord,
    user: User = Depends(require_admin_or_guru),
    db: Session = Depends(get_db),
):
    if not payload.id_siswa and not payload.student_id and not payload.nisn:
        raise HTTPException(
            status_code=422, detail="id_siswa, student_id, atau nisn wajib diisi"
        )
    now = datetime.now(timezone.utc)
    session, schedule = get_open_session_for_today(
        db, payload.session_id, user, now=now
    )
    student_identifier = payload.id_siswa or payload.student_id
    student = (
        db.get(Student, student_identifier)
        if student_identifier
        else db.query(Student).filter(Student.nisn == payload.nisn).first()
    )
    if not student:
        raise HTTPException(
            status_code=404, detail="Siswa tidak ditemukan atau tidak aktif"
        )
    record, already_recorded = record_student(
        db,
        session,
        schedule,
        student,
        check_in=payload.check_in,
        status=payload.status,
        notes=payload.notes,
        now=now,
    )
    return {
        **DailyOut.model_validate(record).model_dump(),
        "already_recorded": already_recorded,
    }


@router.post("/face/verify", response_model=FaceVerifyOut)
def verify_face_attendance(
    session_id: UUID = Form(...),
    image: UploadFile = File(...),
    check_in: bool = Form(True),
    user: User = Depends(require_admin_or_guru),
    db: Session = Depends(get_db),
):
    """Record attendance in an open session by matching one face photo.

    Candidates are limited to active students of the session schedule's rombels,
    and the margin is computed between different students (never between two
    templates of the same student).
    """

    image_bytes = read_face_upload(image, get_settings().face_upload_max_bytes)
    return verify_session_face(
        db,
        session_id=session_id,
        user=user,
        image_bytes=image_bytes,
        check_in=check_in,
    )


@router.post("/face/verify-bulk", response_model=BulkFaceVerifyOut)
def verify_face_attendance_bulk(
    session_id: UUID = Form(...),
    image: UploadFile = File(...),
    user: User = Depends(require_admin_or_guru),
    db: Session = Depends(get_db),
):
    """Preview attendance for every face in one classroom photo (no recording)."""

    image_bytes = read_face_upload(image, get_settings().face_upload_max_bytes)
    return verify_session_faces_bulk(
        db,
        session_id=session_id,
        user=user,
        image_bytes=image_bytes,
    )


@router.post("/face/scan", response_model=BulkFaceVerifyOut)
def scan_face_attendance_frame(
    session_id: UUID = Form(...),
    image: UploadFile = File(...),
    user: User = Depends(require_admin_or_guru),
    db: Session = Depends(get_db),
):
    """Scan one small camera frame for attendance; no recording, no photo stored."""

    settings = get_settings()
    image_bytes = read_face_upload(image, settings.face_upload_max_bytes)
    return verify_session_faces_bulk(
        db,
        session_id=session_id,
        user=user,
        image_bytes=image_bytes,
        det_size=settings.face_attendance_scan_det_size,
        max_faces=settings.face_attendance_scan_max_faces,
        allow_empty=True,
    )


@router.post("/face/record-bulk", response_model=BulkFaceRecordOut)
def record_face_attendance_bulk(
    payload: BulkFaceRecordRequest,
    user: User = Depends(require_admin_or_guru),
    db: Session = Depends(get_db),
):
    """Record the students the teacher selected after reviewing a bulk preview."""

    return record_session_faces_bulk(
        db,
        session_id=payload.session_id,
        user=user,
        matches=payload.matches,
    )


@router.get("/event/{schedule_event_id}", response_model=list[EventAttendanceOut])
def list_event_attendance(
    schedule_event_id: UUID,
    current: User = Depends(require_admin_or_guru),
    db: Session = Depends(get_db),
):
    event = db.get(ScheduleEvent, schedule_event_id)
    if not event or event.event_type != ScheduleEventType.EXAM:
        raise HTTPException(status_code=404, detail="Jadwal ujian tidak ditemukan")
    _require_exam_supervisor(event, current, db)

    rows = (
        db.query(Student, EventAttendance)
        .outerjoin(
            EventAttendance,
            (EventAttendance.student_id == Student.id)
            & (EventAttendance.schedule_event_id == schedule_event_id),
        )
        .filter(Student.rombel_id == event.rombel_id, Student.is_active.is_(True))
        .order_by(Student.full_name)
        .all()
    )
    return [
        EventAttendanceOut(
            student_id=student.id,
            full_name=student.full_name,
            nisn=student.nisn,
            status=attendance.status if attendance else None,
            recorded_at=attendance.recorded_at if attendance else None,
        )
        for student, attendance in rows
    ]


@router.post("/event/record", response_model=EventAttendanceOut)
def record_event_attendance(
    payload: EventAttendanceRecord,
    user: User = Depends(require_admin_or_guru),
    db: Session = Depends(get_db),
):
    event = db.get(ScheduleEvent, payload.schedule_event_id)
    if not event or event.event_type != ScheduleEventType.EXAM:
        raise HTTPException(status_code=404, detail="Jadwal ujian tidak ditemukan")
    _require_exam_supervisor(event, user, db)
    student = db.get(Student, payload.student_id)
    if not student or not student.is_active:
        raise HTTPException(
            status_code=404, detail="Siswa tidak ditemukan atau tidak aktif"
        )
    if student.rombel_id != event.rombel_id:
        raise HTTPException(
            status_code=422, detail="Siswa bukan peserta pada rombel ujian ini"
        )

    existing = (
        db.query(EventAttendance)
        .filter(
            EventAttendance.schedule_event_id == event.id,
            EventAttendance.student_id == student.id,
        )
        .first()
    )
    if existing:
        return EventAttendanceOut(
            student_id=student.id,
            full_name=student.full_name,
            nisn=student.nisn,
            status=existing.status,
            recorded_at=existing.recorded_at,
            already_recorded=True,
        )

    attendance = EventAttendance(
        schedule_event_id=event.id,
        student_id=student.id,
        status=payload.status,
        notes=payload.notes,
        recorded_by=user.id,
    )
    db.add(attendance)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = (
            db.query(EventAttendance)
            .filter(
                EventAttendance.schedule_event_id == event.id,
                EventAttendance.student_id == student.id,
            )
            .first()
        )
        if not existing:
            raise
        return EventAttendanceOut(
            student_id=student.id,
            full_name=student.full_name,
            nisn=student.nisn,
            status=existing.status,
            recorded_at=existing.recorded_at,
            already_recorded=True,
        )
    db.refresh(attendance)
    return EventAttendanceOut(
        student_id=student.id,
        full_name=student.full_name,
        nisn=student.nisn,
        status=attendance.status,
        recorded_at=attendance.recorded_at,
    )


def _require_exam_supervisor(event: ScheduleEvent, user: User, db: Session) -> None:
    if user.role == Role.ADMIN:
        return
    supervisor = (
        db.query(Teacher)
        .filter(
            Teacher.user_id == user.id,
            Teacher.id == event.teacher_id,
            Teacher.is_active.is_(True),
        )
        .first()
    )
    if not supervisor:
        raise HTTPException(
            status_code=403,
            detail="Absensi hanya dapat dikelola oleh guru pengawas ujian",
        )


@router.get("/daily", response_model=list[DailyOut])
def list_daily(
    attendance_date: date | None = None,
    student_id: UUID | None = None,
    session_id: UUID | None = None,
    schedule_event_id: UUID | None = None,
    current: User = Depends(require_admin_or_guru),
    db: Session = Depends(get_db),
):
    query = db.query(DailyAttendance, Student.full_name).join(
        Student, Student.id == DailyAttendance.student_id
    )
    if session_id:
        session = db.get(AttendanceSession, session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Sesi absensi tidak ditemukan")
        schedule = db.get(ScheduleEvent, session.schedule_event_id)
        require_schedule_teacher(schedule, current, db)
        query = query.filter(
            DailyAttendance.schedule_event_id == session.schedule_event_id,
            DailyAttendance.date == session.session_date,
        )
    else:
        if attendance_date:
            query = query.filter(DailyAttendance.date == attendance_date)
        if schedule_event_id:
            query = query.filter(DailyAttendance.schedule_event_id == schedule_event_id)
        if current.role == Role.GURU:
            teacher = (
                db.query(Teacher)
                .filter(Teacher.user_id == current.id, Teacher.is_active.is_(True))
                .first()
            )
            if not teacher:
                return []
            teacher_schedules = db.query(ScheduleEvent.id).filter(
                ScheduleEvent.teacher_id == teacher.id
            )
            query = query.filter(
                DailyAttendance.schedule_event_id.in_(teacher_schedules)
            )
    if student_id:
        query = query.filter(DailyAttendance.student_id == student_id)
    return [
        {
            **DailyOut.model_validate(record).model_dump(),
            "student_name": student_name,
        }
        for record, student_name in query.order_by(
            DailyAttendance.date.desc(), Student.full_name
        ).all()
    ]


@router.get("/teacher/dashboard-stats", response_model=TeacherDashboardStatsOut)
def get_teacher_dashboard_stats(
    current: User = Depends(require_admin_or_guru),
    db: Session = Depends(get_db),
):
    teacher = None
    if current.role == Role.GURU:
        teacher = (
            db.query(Teacher)
            .filter(Teacher.user_id == current.id, Teacher.is_active.is_(True))
            .first()
        )
        if not teacher:
            raise HTTPException(
                status_code=404, detail="Profil guru aktif tidak ditemukan"
            )
    else:
        # Admin testing fallback: pick first active teacher
        teacher = db.query(Teacher).filter(Teacher.is_active.is_(True)).first()
        if not teacher:
            raise HTTPException(status_code=404, detail="Belum ada guru yang terdaftar")

    teacher_name = teacher.user.full_name if teacher.user else current.full_name
    now_local = datetime.now(ATTENDANCE_TIMEZONE)
    today = now_local.date()
    now_time = now_local.time()

    # Active academic year
    active_year = (
        db.query(AcademicYear).filter(AcademicYear.is_active.is_(True)).first()
    )
    year_id = active_year.id if active_year else None

    # Teacher's schedules today (KBM)
    today_schedules_query = db.query(ScheduleEvent).filter(
        ScheduleEvent.teacher_id == teacher.id,
        ScheduleEvent.event_type == ScheduleEventType.KBM,
        ScheduleEvent.day_of_week == today.weekday(),
    )
    if year_id:
        today_schedules_query = today_schedules_query.filter(
            ScheduleEvent.academic_year_id == year_id
        )
    today_schedules = today_schedules_query.order_by(ScheduleEvent.start_time).all()

    # Determine currently active or upcoming schedule
    active_sched_event = None
    is_active_now = False

    for s in today_schedules:
        if s.start_time <= now_time <= s.end_time:
            active_sched_event = s
            is_active_now = True
            break

    if not active_sched_event:
        for s in today_schedules:
            if s.start_time > now_time:
                active_sched_event = s
                break

    if not active_sched_event and today_schedules:
        active_sched_event = today_schedules[0]

    active_summary = None
    if active_sched_event:
        rombel = db.get(Rombel, active_sched_event.rombel_id)
        subject = db.get(Subject, active_sched_event.subject_id)
        students_in_rombel = (
            db.query(Student)
            .filter(
                Student.rombel_id.in_(active_sched_event.rombel_ids),
                Student.is_active.is_(True),
            )
            .all()
        )
        total_students = len(students_in_rombel)
        student_ids = [st.id for st in students_in_rombel]

        records_today = (
            db.query(DailyAttendance)
            .filter(
                DailyAttendance.student_id.in_(student_ids),
                DailyAttendance.date == today,
                DailyAttendance.schedule_event_id == active_sched_event.id,
            )
            .all()
            if student_ids
            else []
        )
        hadir_cnt = sum(1 for r in records_today if r.status == AttendanceStatus.HADIR)
        terlambat_cnt = sum(
            1 for r in records_today if r.status == AttendanceStatus.TERLAMBAT
        )
        recorded_cnt = len(records_today)
        unrecorded_cnt = max(0, total_students - recorded_cnt)

        active_summary = ActiveScheduleSummary(
            schedule_id=active_sched_event.id,
            title=active_sched_event.title,
            rombel_name=rombel.name if rombel else "-",
            subject_name=subject.name if subject else "-",
            start_time=active_sched_event.start_time,
            end_time=active_sched_event.end_time,
            is_currently_active=is_active_now,
            total_students=total_students,
            recorded_count=recorded_cnt,
            hadir_count=hadir_cnt,
            terlambat_count=terlambat_cnt,
            unrecorded_count=unrecorded_cnt,
        )

    # All schedules of this teacher (for attendance rates per schedule/class)
    all_teacher_schedules = (
        db.query(ScheduleEvent)
        .filter(
            ScheduleEvent.teacher_id == teacher.id,
            ScheduleEvent.event_type == ScheduleEventType.KBM,
        )
        .all()
    )

    all_rombel_ids = set()
    for s in all_teacher_schedules:
        all_rombel_ids.update(s.rombel_ids)
    teacher_schedule_ids = [s.id for s in all_teacher_schedules]

    # Schedule attendance rates
    schedule_rates: list[ScheduleAttendanceStat] = []
    for s in all_teacher_schedules:
        rombel = db.get(Rombel, s.rombel_id)
        subject = db.get(Subject, s.subject_id)
        students_in_s = (
            db.query(Student)
            .filter(Student.rombel_id.in_(s.rombel_ids), Student.is_active.is_(True))
            .all()
        )
        s_student_ids = [st.id for st in students_in_s]
        s_total_students = len(students_in_s)

        if s_student_ids:
            total_attendance_records = (
                db.query(DailyAttendance)
                .filter(
                    DailyAttendance.student_id.in_(s_student_ids),
                    DailyAttendance.schedule_event_id == s.id,
                )
                .all()
            )
            total_recs = len(total_attendance_records)
            present_recs = sum(
                1
                for r in total_attendance_records
                if r.status in (AttendanceStatus.HADIR, AttendanceStatus.TERLAMBAT)
            )
            rate = (
                round((present_recs / total_recs * 100.0), 1) if total_recs > 0 else 0.0
            )
        else:
            present_recs = 0
            rate = 0.0

        schedule_rates.append(
            ScheduleAttendanceStat(
                schedule_id=s.id,
                title=s.title,
                rombel_name=rombel.name if rombel else "-",
                subject_name=subject.name if subject else "-",
                day_of_week=s.day_of_week,
                start_time=s.start_time,
                end_time=s.end_time,
                total_students=s_total_students,
                present_count=present_recs,
                attendance_rate=rate,
            )
        )

    # Sort schedule attendance rates descending
    schedule_rates.sort(key=lambda x: x.attendance_rate, reverse=True)

    # Calculate student attendance statistics for students in this teacher's classes
    teacher_students = (
        db.query(Student)
        .filter(Student.rombel_id.in_(all_rombel_ids), Student.is_active.is_(True))
        .all()
        if all_rombel_ids
        else []
    )

    student_stats_list: list[StudentAttendanceStat] = []
    for st in teacher_students:
        rombel = db.get(Rombel, st.rombel_id)
        records = (
            db.query(DailyAttendance)
            .filter(
                DailyAttendance.student_id == st.id,
                DailyAttendance.schedule_event_id.in_(teacher_schedule_ids),
            )
            .all()
        )
        hadir_c = sum(1 for r in records if r.status == AttendanceStatus.HADIR)
        terlambat_c = sum(1 for r in records if r.status == AttendanceStatus.TERLAMBAT)
        izin_c = sum(1 for r in records if r.status == AttendanceStatus.IZIN)
        sakit_c = sum(1 for r in records if r.status == AttendanceStatus.SAKIT)
        alpa_c = sum(1 for r in records if r.status == AttendanceStatus.ALPA)
        total_rec = len(records)
        unexcused = alpa_c + sakit_c + izin_c
        att_rate = (
            round(((hadir_c + terlambat_c) / total_rec * 100.0), 1)
            if total_rec > 0
            else 0.0
        )

        student_stats_list.append(
            StudentAttendanceStat(
                student_id=st.id,
                full_name=st.full_name,
                nisn=st.nisn,
                rombel_name=rombel.name if rombel else "-",
                hadir_count=hadir_c,
                terlambat_count=terlambat_c,
                izin_count=izin_c,
                sakit_count=sakit_c,
                alpa_count=alpa_c,
                total_unexcused=unexcused,
                total_recorded=total_rec,
                attendance_rate=att_rate,
            )
        )

    # Top absent students: sort by alpa desc, unexcused desc, hadir asc
    # Filter to students who have at least 1 absence (unexcused > 0)
    top_absent = sorted(
        [s for s in student_stats_list if s.total_unexcused > 0],
        key=lambda x: (x.alpa_count, x.total_unexcused, -x.hadir_count),
        reverse=True,
    )[:5]

    # Top diligent students: sort by attendance_rate desc, hadir_count desc, alpa asc
    # Filter to students who have records
    top_diligent = sorted(
        [s for s in student_stats_list if s.total_recorded > 0],
        key=lambda x: (x.attendance_rate, x.hadir_count, -x.alpa_count),
        reverse=True,
    )[:5]

    return TeacherDashboardStatsOut(
        teacher_name=teacher_name,
        today_date=today,
        active_schedule=active_summary,
        today_schedules_count=len(today_schedules),
        top_absent_students=top_absent,
        top_diligent_students=top_diligent,
        schedule_attendance_rates=schedule_rates,
    )


def _session_schedule_and_school(
    db: Session, session: AttendanceSession, user: User
) -> ScheduleEvent:
    schedule = db.get(ScheduleEvent, session.schedule_event_id)
    if schedule is None:
        raise HTTPException(status_code=404, detail="Jadwal sesi tidak ditemukan")
    require_schedule_teacher(schedule, user, db)
    return schedule


def _session_students(db: Session, schedule: ScheduleEvent) -> list[Student]:
    students = (
        db.query(Student)
        .filter(
            Student.rombel_id.in_(schedule.rombel_ids),
            Student.is_active.is_(True),
        )
        .order_by(Student.full_name, Student.id)
        .all()
    )
    unique: dict[UUID, Student] = {}
    for student in students:
        unique.setdefault(student.id, student)
    return list(unique.values())


def _daily_grade_rows(
    db: Session,
    session: AttendanceSession,
    schedule: ScheduleEvent,
    user: User,
    students: list[Student],
) -> SessionDailyGradesOut:
    term = (
        db.query(AcademicTerm)
        .filter(
            AcademicTerm.academic_year_id == schedule.academic_year_id,
            AcademicTerm.start_date <= session.session_date,
            AcademicTerm.end_date >= session.session_date,
        )
        .first()
    )
    grades = {
        grade.student_id: grade
        for grade in db.query(SessionDailyGrade)
        .filter(SessionDailyGrade.session_id == session.id)
        .all()
    }
    cards = {}
    if term is not None:
        cards = {
            card.student_id: card
            for card in db.query(ReportCard)
            .filter(
                ReportCard.academic_year_id == term.academic_year_id,
                ReportCard.semester == term.semester,
                ReportCard.student_id.in_([student.id for student in students]),
            )
            .all()
        }
    subject = db.get(Subject, schedule.subject_id)
    rows = []
    for student in students:
        grade = grades.get(student.id)
        card = cards.get(student.id)
        locked = bool(card and card.status == ReportStatus.FINAL)
        rows.append(
            SessionDailyGradeStudent(
                student_id=student.id,
                full_name=student.full_name,
                nisn=student.nisn,
                knowledge_score=(
                    float(grade.knowledge_score)
                    if grade and grade.knowledge_score is not None
                    else None
                ),
                skills_score=(
                    float(grade.skills_score)
                    if grade and grade.skills_score is not None
                    else None
                ),
                card_status=card.status if card else None,
                grade_locked=locked,
            )
        )
    return SessionDailyGradesOut(
        session_id=session.id,
        subject_id=schedule.subject_id,
        subject_name=subject.name if subject else "",
        is_open=session.closed_at is None,
        can_edit=session.closed_at is None,
        students=rows,
    )


@router.put("/daily/sessions/{session_id}/material", response_model=AttendanceSessionOut)
def update_session_material(
    session_id: UUID,
    payload: SessionMaterialUpdate,
    current: User = Depends(require_admin_or_guru),
    db: Session = Depends(get_db),
):
    session = db.get(AttendanceSession, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Sesi absensi tidak ditemukan")
    _session_schedule_and_school(db, session, current)
    if session.closed_at is not None:
        raise HTTPException(
            status_code=409,
            detail="Sesi sudah ditutup. Buka kembali sesi untuk mengubah materi.",
        )
    cleaned = (payload.material or "").strip() or None
    if cleaned and len(cleaned) > 5000:
        raise HTTPException(status_code=422, detail="Materi maksimal 5000 karakter")
    session.material = cleaned
    session.material_updated_by = current.id
    session.material_updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(session)
    return _session_out(db, session)


@router.get("/daily/sessions/{session_id}/grades", response_model=SessionDailyGradesOut)
def get_session_daily_grades(
    session_id: UUID,
    current: User = Depends(require_admin_or_guru),
    db: Session = Depends(get_db),
):
    session = db.get(AttendanceSession, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Sesi absensi tidak ditemukan")
    schedule = _session_schedule_and_school(db, session, current)
    return _daily_grade_rows(
        db, session, schedule, current, _session_students(db, schedule)
    )


@router.put("/daily/sessions/{session_id}/grades", response_model=SessionDailyGradesSaved)
def save_session_daily_grades(
    session_id: UUID,
    payload: SessionDailyGradeBatch,
    current: User = Depends(require_admin_or_guru),
    db: Session = Depends(get_db),
):
    session = db.get(AttendanceSession, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Sesi absensi tidak ditemukan")
    schedule = _session_schedule_and_school(db, session, current)
    if session.closed_at is not None:
        raise HTTPException(
            status_code=409,
            detail="Sesi sudah ditutup. Buka kembali sesi untuk mengubah nilai harian.",
        )
    students = {student.id: student for student in _session_students(db, schedule)}
    entries = payload.entries
    ids = [entry.student_id for entry in entries]
    if len(set(ids)) != len(ids):
        raise HTTPException(status_code=422, detail="Siswa tidak boleh duplikat")
    missing = [str(student_id) for student_id in ids if student_id not in students]
    if missing:
        raise HTTPException(
            status_code=422,
            detail="Ada siswa yang bukan peserta sesi ini",
        )
    term = (
        db.query(AcademicTerm)
        .filter(
            AcademicTerm.academic_year_id == schedule.academic_year_id,
            AcademicTerm.start_date <= session.session_date,
            AcademicTerm.end_date >= session.session_date,
        )
        .first()
    )
    cards = {}
    if term is not None:
        cards = {
            card.student_id: card
            for card in db.query(ReportCard)
            .filter(
                ReportCard.academic_year_id == term.academic_year_id,
                ReportCard.semester == term.semester,
                ReportCard.student_id.in_(ids),
            )
            .with_for_update()
            .all()
        }
    existing = {
        row.student_id: row
        for row in db.query(SessionDailyGrade)
        .filter(SessionDailyGrade.session_id == session.id)
        .all()
    }
    now = datetime.now(timezone.utc)
    saved = cleared = 0
    for entry in entries:
        card = cards.get(entry.student_id)
        current_row = existing.get(entry.student_id)
        old_k = float(current_row.knowledge_score) if current_row and current_row.knowledge_score is not None else None
        old_s = float(current_row.skills_score) if current_row and current_row.skills_score is not None else None
        if card and card.status == ReportStatus.FINAL and (
            old_k != entry.knowledge_score or old_s != entry.skills_score
        ):
            raise HTTPException(
                status_code=409,
                detail=f"Rapor {card.student_name} sudah final dan nilai harian terkunci",
            )
        if entry.knowledge_score is None and entry.skills_score is None:
            if current_row is not None:
                db.delete(current_row)
                cleared += 1
            continue
        if current_row is None:
            current_row = SessionDailyGrade(
                session_id=session.id,
                student_id=entry.student_id,
                created_at=now,
            )
            db.add(current_row)
        current_row.knowledge_score = entry.knowledge_score
        current_row.skills_score = entry.skills_score
        current_row.updated_by = current.id
        current_row.updated_at = now
        saved += 1
    db.commit()
    result = _daily_grade_rows(db, session, schedule, current, list(students.values()))
    return SessionDailyGradesSaved(
        saved_count=saved, cleared_count=cleared, students=result.students
    )
