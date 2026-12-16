import os
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy.engine import make_url

from app.db import SessionLocal
from app.models import (
    AcademicYear,
    AttendanceStatus,
    AttendanceConfig,
    DailyAttendance,
    EventAttendance,
    EventAttendanceStatus,
    ExamPeriod,
    ExamPeriodType,
    Role,
    Rombel,
    ScheduleEvent,
    ScheduleEventType,
    Student,
    Subject,
    Teacher,
    TeacherAttendance,
    TeacherSubject,
    User,
)
from app.security import hash_password


def main() -> None:
    database_url = make_url(os.environ.get("DATABASE_URL", ""))
    if (
        os.environ.get("E2E_TEST_MODE") != "1"
        or database_url.drivername != "postgresql+psycopg"
        or database_url.database != "absensi_e2e"
        or database_url.host != "db"
    ):
        raise SystemExit(
            "Refusing to seed: this script only supports the isolated E2E database."
        )

    today = datetime.now(ZoneInfo("Asia/Makassar")).date()
    db = SessionLocal()
    try:
        admin = User(
            username="e2e-admin",
            hashed_password=hash_password("e2e-admin-pass"),
            full_name="E2E Administrator",
            role=Role.ADMIN,
        )
        teacher_user = User(
            username="e2e-guru",
            hashed_password=hash_password("e2e-guru-pass"),
            full_name="E2E Guru",
            role=Role.GURU,
        )
        subject_teacher_user = User(
            username="e2e-mapel",
            hashed_password=hash_password("e2e-mapel-pass"),
            full_name="E2E Mapel",
            role=Role.GURU,
        )
        homeroom_teacher_user = User(
            username="e2e-wali",
            hashed_password=hash_password("e2e-wali-pass"),
            full_name="E2E Wali",
            role=Role.GURU,
        )
        ekskul_teacher_user = User(
            username="e2e-ekskul",
            hashed_password=hash_password("e2e-ekskul-pass"),
            full_name="E2E Pembina Ekskul",
            role=Role.GURU_EKSKUL,
        )
        year = AcademicYear(year_name="2098/2099", is_active=True)
        db.add_all(
            [
                admin,
                teacher_user,
                subject_teacher_user,
                homeroom_teacher_user,
                ekskul_teacher_user,
                year,
            ]
        )
        db.flush()

        teacher = Teacher(user_id=teacher_user.id, nip="E2E-001")
        subject_teacher = Teacher(user_id=subject_teacher_user.id, nip="E2E-002")
        homeroom_teacher = Teacher(user_id=homeroom_teacher_user.id, nip="E2E-003")
        ekskul_teacher = Teacher(
            user_id=ekskul_teacher_user.id, nip="E2E-004"
        )
        rombel = Rombel(name="E2E Kelas 7A", academic_year_id=year.id)
        rombel_combined = Rombel(
            name="E2E Kelas 7B",
            academic_year_id=year.id,
            homeroom_teacher_id=teacher_user.id,
        )
        rombel_subject_c = Rombel(name="E2E Kelas 7C", academic_year_id=year.id)
        rombel_subject_d = Rombel(name="E2E Kelas 7D", academic_year_id=year.id)
        rombel_wali = Rombel(
            name="E2E Kelas 7E",
            academic_year_id=year.id,
            homeroom_teacher_id=homeroom_teacher_user.id,
        )
        rombel_scheduled = Rombel(name="E2E Kelas 7F", academic_year_id=year.id)
        subject = Subject(code="E2E-MTK", name="E2E Matematika", sort_order=1)
        subject_ipa = Subject(code="E2E-IPA", name="E2E IPA", sort_order=2)
        db.add_all(
            [
                teacher,
                subject_teacher,
                homeroom_teacher,
                ekskul_teacher,
                rombel,
                rombel_combined,
                rombel_subject_c,
                rombel_subject_d,
                rombel_wali,
                rombel_scheduled,
                subject,
                subject_ipa,
            ]
        )
        db.flush()
        db.add_all(
            [
                TeacherSubject(teacher_id=teacher.id, subject_id=subject.id),
                TeacherSubject(
                    teacher_id=subject_teacher.id, subject_id=subject_ipa.id
                ),
            ]
        )
        student = Student(
            nisn="E2E-0001",
            full_name="E2E Siswa",
            gender="L",
            rombel_id=rombel.id,
        )
        report_student = Student(
            nisn="E2E-REPORT-1",
            full_name="E2E Report Siswa",
            gender="P",
            rombel_id=rombel.id,
        )
        extra_students = [
            Student(
                nisn=f"E2E-TEACHER-{index}",
                full_name=f"E2E Murid {name}",
                gender="L",
                rombel_id=rombel_item.id,
            )
            for index, (name, rombel_item) in enumerate(
                [
                    ("7B", rombel_combined),
                    ("7C", rombel_subject_c),
                    ("7D", rombel_subject_d),
                    ("7E", rombel_wali),
                    ("7F", rombel_scheduled),
                ],
                start=1,
            )
        ]
        second_homeroom_student = Student(
            nisn="E2E-TEACHER-7E-2",
            full_name="E2E Peserta 7E Dua",
            gender="P",
            rombel_id=rombel_wali.id,
        )
        period = ExamPeriod(
            academic_year_id=year.id,
            period_type=ExamPeriodType.GANJIL,
            start_date=today,
            end_date=today + timedelta(days=14),
        )
        db.add_all(
            [
                student,
                report_student,
                *extra_students,
                second_homeroom_student,
                period,
            ]
        )
        db.flush()

        now = datetime.now(ZoneInfo("Asia/Makassar"))
        start_time = (
            (now - timedelta(minutes=5)).time().replace(second=0, microsecond=0)
        )
        end_time = (now + timedelta(minutes=30)).time().replace(second=0, microsecond=0)
        if end_time <= start_time:
            # Keep the fixture close to "now" even when the 30-minute window
            # crosses midnight; starting at 00:00 would mark attendance late.
            end_time = time(23, 59)
            if start_time > end_time:
                start_time = time(0, 0)
        # Teacher e-Rapor fixtures use a different weekday so they never change
        # the "today" teacher-attendance fixtures above.
        extra_day = (today.weekday() + 1) % 7
        db.add_all(
            [
                AttendanceConfig(
                    config_name="E2E",
                    check_in_start=time(0, 0),
                    check_in_end=time(23, 59),
                    check_out_start=time(0, 0),
                    check_out_end=time(23, 59),
                    late_threshold=time(23, 59),
                ),
                ScheduleEvent(
                    event_type=ScheduleEventType.KBM,
                    title="E2E KBM",
                    academic_year_id=year.id,
                    rombel_id=rombel.id,
                    subject_id=subject.id,
                    teacher_id=teacher.id,
                    day_of_week=today.weekday(),
                    start_time=start_time,
                    end_time=end_time,
                ),
                ScheduleEvent(
                    event_type=ScheduleEventType.KBM,
                    title="E2E KBM Matematika 7F",
                    academic_year_id=year.id,
                    rombel_id=rombel_scheduled.id,
                    subject_id=subject.id,
                    teacher_id=teacher.id,
                    day_of_week=extra_day,
                    start_time=time(8, 0),
                    end_time=time(9, 0),
                ),
                ScheduleEvent(
                    event_type=ScheduleEventType.KBM,
                    title="E2E KBM IPA 7C",
                    academic_year_id=year.id,
                    rombel_id=rombel_subject_c.id,
                    subject_id=subject_ipa.id,
                    teacher_id=subject_teacher.id,
                    day_of_week=extra_day,
                    start_time=time(9, 0),
                    end_time=time(10, 0),
                ),
                ScheduleEvent(
                    event_type=ScheduleEventType.KBM,
                    title="E2E KBM IPA 7D",
                    academic_year_id=year.id,
                    rombel_id=rombel_subject_d.id,
                    subject_id=subject_ipa.id,
                    teacher_id=subject_teacher.id,
                    day_of_week=extra_day,
                    start_time=time(10, 0),
                    end_time=time(11, 0),
                ),
                ScheduleEvent(
                    event_type=ScheduleEventType.EXAM,
                    title="E2E Ujian Matematika",
                    academic_year_id=year.id,
                    exam_period_id=period.id,
                    rombel_id=rombel.id,
                    subject_id=subject.id,
                    teacher_id=teacher.id,
                    schedule_date=today,
                    start_time=time(10, 0),
                    end_time=time(11, 0),
                ),
            ]
        )
        db.flush()
        kbm = db.query(ScheduleEvent).filter(ScheduleEvent.title == "E2E KBM").one()
        exam = (
            db.query(ScheduleEvent)
            .filter(ScheduleEvent.title == "E2E Ujian Matematika")
            .one()
        )
        db.add_all(
            [
                DailyAttendance(
                    student_id=report_student.id,
                    schedule_event_id=kbm.id,
                    date=today,
                    check_in_time=now.astimezone(ZoneInfo("UTC")),
                    status=AttendanceStatus.HADIR,
                    notes="Fixture laporan harian",
                ),
                TeacherAttendance(
                    teacher_id=teacher.id,
                    date=today,
                    check_in_time=now.astimezone(ZoneInfo("UTC")),
                    check_in_ip="10.0.0.7",
                    status=AttendanceStatus.TERLAMBAT,
                    notes="Fixture absensi guru",
                ),
                EventAttendance(
                    schedule_event_id=exam.id,
                    student_id=report_student.id,
                    status=EventAttendanceStatus.IZIN,
                    notes="Fixture laporan ujian",
                ),
            ]
        )
        db.commit()
        print("Seeded isolated E2E users and school fixtures.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
