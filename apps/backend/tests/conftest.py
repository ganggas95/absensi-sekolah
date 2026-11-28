from __future__ import annotations

from datetime import datetime, time, timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings
from app.db import Base, get_db
from app.deps import current_user
from app.main import app
from app.models import (
    AcademicYear,
    AttendanceSession,
    Role,
    Rombel,
    ScheduleEvent,
    ScheduleEventType,
    Student,
    Subject,
    Teacher,
    User,
)
from app.services.attendance_records import local_today

from face_support import make_user


@pytest.fixture
def face_env(monkeypatch):
    """Force the deterministic stub engine used by E2E and unit tests."""

    monkeypatch.setenv("FACE_ENGINE", "stub")
    monkeypatch.setenv("E2E_TEST_MODE", "1")
    monkeypatch.setenv(
        "DATABASE_URL", "postgresql+psycopg://e2e:e2e-only@localhost/absensi_e2e"
    )
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def face_settings(face_env, monkeypatch):
    """Change one or more face settings during a test."""

    def update(**values):
        for key, value in values.items():
            monkeypatch.setenv(key.upper(), str(value))
        get_settings.cache_clear()

    return update


class FaceApp:
    """Isolated SQLite app with overridable DB session and current user."""

    def __init__(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine)
        self.session = sessionmaker(
            bind=self.engine, autoflush=False, autocommit=False
        )()
        self.app = app
        self.client = TestClient(self.app)
        self.admin = make_user(Role.ADMIN, "Admin Wajah")

        def override_get_db():
            yield self.session

        self.app.dependency_overrides[get_db] = override_get_db
        self.app.dependency_overrides[current_user] = lambda: self.admin

    def as_user(self, user: User) -> TestClient:
        self.app.dependency_overrides[current_user] = lambda: user
        return self.client

    def build_school(
        self,
        *,
        start_time: time = time(8, 0),
        end_time: time = time(9, 0),
        closed: bool = False,
    ):
        db = self.session
        teacher_user = make_user(Role.GURU, "Guru Wajah")
        other_teacher_user = make_user(Role.GURU, "Guru Lain")
        year = AcademicYear(year_name=f"TA-{uuid4().hex[:8]}", is_active=True)
        subject = Subject(code=f"MP-{uuid4().hex[:6]}", name=f"Mapel {uuid4().hex[:6]}")
        rombel = Rombel(name="Kelas 7A", academic_year=year)
        other_rombel = Rombel(name="Kelas 7B", academic_year=year)
        teacher = Teacher(user=teacher_user, nip=f"NIP-{uuid4().hex[:6]}")
        other_teacher = Teacher(user=other_teacher_user, nip=f"NIP-{uuid4().hex[:6]}")
        student = Student(
            nisn=f"90{uuid4().int % 10**8:08d}",
            full_name="Siswa Wajah",
            gender="L",
            rombel=rombel,
        )
        other_student = Student(
            nisn=f"91{uuid4().int % 10**8:08d}",
            full_name="Siswa Lain",
            gender="P",
            rombel=rombel,
        )
        outside_student = Student(
            nisn=f"92{uuid4().int % 10**8:08d}",
            full_name="Siswa Luar",
            gender="L",
            rombel=other_rombel,
        )
        db.add_all(
            [
                self.admin,
                teacher_user,
                other_teacher_user,
                year,
                subject,
                rombel,
                other_rombel,
                teacher,
                other_teacher,
                student,
                other_student,
                outside_student,
            ]
        )
        db.flush()
        schedule = ScheduleEvent(
            event_type=ScheduleEventType.KBM,
            title="KBM Wajah",
            academic_year_id=year.id,
            rombel_id=rombel.id,
            subject_id=subject.id,
            teacher_id=teacher.id,
            day_of_week=local_today().weekday(),
            start_time=start_time,
            end_time=end_time,
        )
        db.add(schedule)
        db.flush()
        attendance_session = AttendanceSession(
            schedule_event_id=schedule.id,
            session_date=local_today(),
            opened_by=self.admin.id,
            closed_at=datetime.now(timezone.utc) if closed else None,
        )
        db.add(attendance_session)
        db.commit()
        db.refresh(attendance_session)
        return {
            "admin": self.admin,
            "teacher_user": teacher_user,
            "other_teacher_user": other_teacher_user,
            "teacher": teacher,
            "other_teacher": other_teacher,
            "year": year,
            "subject": subject,
            "rombel": rombel,
            "other_rombel": other_rombel,
            "student": student,
            "other_student": other_student,
            "outside_student": outside_student,
            "schedule": schedule,
            "session": attendance_session,
        }

    def close(self):
        self.app.dependency_overrides.clear()
        self.session.close()


@pytest.fixture
def face_app(face_env):
    fixture = FaceApp()
    yield fixture
    fixture.close()
