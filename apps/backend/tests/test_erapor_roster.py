from datetime import time
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.deps import current_user
from app.main import app
from app.models import (
    AcademicYear,
    GradingMode,
    ReportCard,
    ReportCardSubject,
    ReportStatus,
    Role,
    Rombel,
    ScheduleEvent,
    ScheduleEventType,
    Semester,
    Student,
    Subject,
    Teacher,
    User,
)


@pytest.fixture
def roster_env():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    sessions = sessionmaker(
        bind=engine, autoflush=False, autocommit=False, expire_on_commit=False
    )
    db = sessions()
    admin = User(
        id=uuid4(),
        username="roster-admin",
        hashed_password="unused",
        full_name="Admin Roster",
        role=Role.ADMIN,
    )
    guru_user = User(
        id=uuid4(),
        username="roster-guru",
        hashed_password="unused",
        full_name="Guru Roster",
        role=Role.GURU,
    )
    year = AcademicYear(year_name="2098/2099", is_active=True)
    rombel = Rombel(name="Kelas Progres", academic_year=year)
    subject_one = Subject(code="ROSTER-MTK", name="Matematika Progres", sort_order=1)
    subject_two = Subject(code="ROSTER-IPA", name="IPA Progres", sort_order=2)
    extra_subject = Subject(code="ROSTER-PRK", name="Prakarya Progres", sort_order=3)
    teacher = Teacher(user_id=guru_user.id, nip="ROSTER-TEACHER")
    db.add_all(
        [
            admin,
            guru_user,
            year,
            rombel,
            subject_one,
            subject_two,
            extra_subject,
            teacher,
        ]
    )
    db.flush()
    db.add_all(
        [
            ScheduleEvent(
                event_type=ScheduleEventType.KBM,
                title="KBM Progres 1",
                academic_year_id=year.id,
                rombel_id=rombel.id,
                subject_id=subject_one.id,
                teacher_id=teacher.id,
                day_of_week=0,
                start_time=time(8),
                end_time=time(9),
            ),
            ScheduleEvent(
                event_type=ScheduleEventType.KBM,
                title="KBM Progres 2",
                academic_year_id=year.id,
                rombel_id=rombel.id,
                subject_id=subject_two.id,
                teacher_id=teacher.id,
                day_of_week=1,
                start_time=time(8),
                end_time=time(9),
            ),
        ]
    )

    students = {
        name: Student(
            nisn=f"ROSTER-{index}",
            full_name=f"Roster {name}",
            gender="L",
            rombel_id=rombel.id,
        )
        for index, name in enumerate(
            ["Tanpa Rapor", "Sebagian", "Lengkap", "Nilai Nol", "Final Kurang"], start=1
        )
    }
    db.add_all(students.values())
    db.flush()

    def add_card(student, status=ReportStatus.DRAFT, rows=()):
        card = ReportCard(
            academic_year_id=year.id,
            semester=Semester.GANJIL,
            student_id=student.id,
            rombel_id=rombel.id,
            student_name=student.full_name,
            nisn=student.nisn,
            class_level="8",
            rombel_name=rombel.name,
            grading_mode=GradingMode.KKM,
            status=status,
        )
        for subject, score in rows:
            card.subjects.append(
                ReportCardSubject(
                    subject_id=subject.id,
                    subject_name=subject.name,
                    knowledge_score=score,
                    skills_score=score,
                    final_score=score,
                )
            )
        db.add(card)
        return card

    add_card(
        students["Sebagian"],
        rows=[(subject_one, 82), (extra_subject, None)],
    )
    add_card(
        students["Lengkap"],
        rows=[(subject_one, 80), (subject_two, 90)],
    )
    add_card(
        students["Nilai Nol"],
        rows=[(subject_one, 0), (subject_two, None)],
    )
    add_card(
        students["Final Kurang"],
        status=ReportStatus.FINAL,
        rows=[(subject_one, 70)],
    )
    db.commit()
    db.close()

    def override_get_db():
        session = sessions()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[current_user] = lambda: admin
    client = TestClient(app)
    try:
        yield {
            "client": client,
            "engine": engine,
            "sessions": sessions,
            "admin": admin,
            "guru": guru_user,
            "year": year,
            "rombel": rombel,
            "students": students,
            "extra_subject": extra_subject,
        }
    finally:
        app.dependency_overrides.clear()


def roster(client, env):
    return client.get(
        "/api/v1/erapor/rapor/students",
        params={
            "academic_year_id": str(env["year"].id),
            "semester": "GANJIL",
            "rombel_id": str(env["rombel"].id),
        },
    )


def test_roster_progress_counts_missing_subjects(roster_env):
    response = roster(roster_env["client"], roster_env)

    assert response.status_code == 200, response.text
    rows = {row["student_name"]: row for row in response.json()["items"]}
    assert len(rows) == 5

    no_card = rows["Roster Tanpa Rapor"]
    assert no_card["card"] is None
    assert no_card["progress"] == {
        "completed": 0,
        "total": 2,
        "percentage": 0,
        "missing_subjects": ["Matematika Progres", "IPA Progres"],
    }

    partial = rows["Roster Sebagian"]
    assert partial["card"]["status"] == "DRAFT"
    assert partial["progress"] == {
        "completed": 1,
        "total": 3,
        "percentage": 33,
        "missing_subjects": ["IPA Progres", "Prakarya Progres"],
    }

    complete = rows["Roster Lengkap"]
    assert complete["progress"] == {
        "completed": 2,
        "total": 2,
        "percentage": 100,
        "missing_subjects": [],
    }

    zero = rows["Roster Nilai Nol"]
    assert zero["progress"] == {
        "completed": 1,
        "total": 2,
        "percentage": 50,
        "missing_subjects": ["IPA Progres"],
    }


def test_roster_keeps_final_card_gaps_visible(roster_env):
    env = roster_env
    response = roster(env["client"], env)
    final_row = next(
        row
        for row in response.json()["items"]
        if row["student_name"] == "Roster Final Kurang"
    )
    assert final_row["card"]["status"] == "FINAL"
    assert final_row["progress"]["missing_subjects"] == ["IPA Progres"]


def test_roster_handles_a_class_without_scheduled_subjects(roster_env):
    env = roster_env
    sessions = env["sessions"]
    db = sessions()
    try:
        year = AcademicYear(year_name="2097/2098", is_active=False)
        rombel = Rombel(name="Kelas Kosong", academic_year=year)
        student = Student(
            nisn="ROSTER-EMPTY",
            full_name="Roster Kosong",
            gender="P",
            rombel=rombel,
        )
        db.add_all([year, rombel, student])
        db.commit()
        response = env["client"].get(
            "/api/v1/erapor/rapor/students",
            params={
                "academic_year_id": str(year.id),
                "semester": "GANJIL",
                "rombel_id": str(rombel.id),
            },
        )
        assert response.status_code == 200
        progress = response.json()["items"][0]["progress"]
        assert progress == {
            "completed": 0,
            "total": 0,
            "percentage": None,
            "missing_subjects": [],
        }
    finally:
        db.close()


def test_roster_progress_query_count_does_not_grow_with_students(roster_env):
    env = roster_env
    select_count = {"value": 0}

    def count_selects(_conn, _cursor, statement, _parameters, _context, _executemany):
        if statement.lstrip().upper().startswith("SELECT"):
            select_count["value"] += 1

    event.listen(env["engine"], "before_cursor_execute", count_selects)
    try:
        assert roster(env["client"], env).status_code == 200
        baseline = select_count["value"]

        db = env["sessions"]()
        try:
            for index in range(20):
                db.add(
                    Student(
                        nisn=f"ROSTER-BULK-{index}",
                        full_name=f"Roster Bulk {index}",
                        gender="L",
                        rombel_id=env["rombel"].id,
                    )
                )
            db.commit()
        finally:
            db.close()

        select_count["value"] = 0
        response = roster(env["client"], env)
        assert response.status_code == 200
        assert response.json()["total"] == 25
        assert select_count["value"] == baseline
    finally:
        event.remove(env["engine"], "before_cursor_execute", count_selects)


def test_roster_is_admin_only(roster_env):
    app.dependency_overrides[current_user] = lambda: roster_env["guru"]
    response = roster(roster_env["client"], roster_env)
    assert response.status_code == 403
