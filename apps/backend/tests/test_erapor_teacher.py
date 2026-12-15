from datetime import time
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.deps import current_user
from app.main import app
from app.models import (
    AcademicYear,
    Role,
    Rombel,
    ScheduleEvent,
    ScheduleEventType,
    Student,
    Subject,
    Teacher,
    TeacherSubject,
    User,
)


class ErapoTeacherApp:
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
        self.client = TestClient(app)
        self.admin = self._user("erapor-admin", Role.ADMIN, "Admin E-Rapor")

        def override_get_db():
            yield self.session

        app.dependency_overrides[get_db] = override_get_db
        app.dependency_overrides[current_user] = lambda: self.admin

    def _user(self, username: str, role: Role, full_name: str) -> User:
        user = User(
            id=uuid4(),
            username=username,
            hashed_password="unused",
            full_name=full_name,
            role=role,
        )
        self.session.add(user)
        return user

    def teacher(
        self,
        username: str,
        full_name: str,
        *,
        subjects: list[Subject],
        homeroom: list[Rombel] | None = None,
    ) -> Teacher:
        user = self._user(username, Role.GURU, full_name)
        self.session.flush()
        teacher = Teacher(user_id=user.id, nip=f"NIP-{username}")
        self.session.add(teacher)
        self.session.flush()
        for subject in subjects:
            self.session.add(
                TeacherSubject(teacher_id=teacher.id, subject_id=subject.id)
            )
        for rombel in homeroom or []:
            rombel.homeroom_teacher_id = user.id
        self.session.flush()
        return teacher

    def as_user(self, user: User) -> TestClient:
        app.dependency_overrides[current_user] = lambda: user
        return self.client

    def close(self):
        self.client.close()
        app.dependency_overrides.clear()
        self.session.close()
        Base.metadata.drop_all(self.engine)
        self.engine.dispose()


@pytest.fixture
def erapo_teacher_app():
    harness = ErapoTeacherApp()
    try:
        yield harness
    finally:
        harness.close()


def _params(year: AcademicYear, rombel: Rombel) -> dict:
    return {
        "academic_year_id": str(year.id),
        "semester": "GANJIL",
        "rombel_id": str(rombel.id),
    }


def _grade_payload(
    year: AcademicYear, rombel: Rombel, subject: Subject, student: Student
) -> dict:
    return {
        **_params(year, rombel),
        "subject_id": str(subject.id),
        "entries": [
            {
                "student_id": str(student.id),
                "final_score": 80,
                "description": "Baik",
            }
        ],
    }


def _build_fixture(app):
    db = app.session
    year = AcademicYear(year_name="2099/2100", is_active=True)
    math = Subject(code="T-MTK", name="Matematika", sort_order=1)
    ipa = Subject(code="T-IPA", name="Ilmu Pengetahuan Alam", sort_order=2)
    ips = Subject(code="T-IPS", name="Ilmu Pengetahuan Sosial", sort_order=3)
    rombel_a = Rombel(name="Kelas A", academic_year=year)
    rombel_b = Rombel(name="Kelas B", academic_year=year)
    rombel_c = Rombel(name="Kelas C", academic_year=year)
    rombel_d = Rombel(name="Kelas D", academic_year=year)
    rombel_e = Rombel(name="Kelas E", academic_year=year)
    db.add_all(
        [year, math, ipa, ips, rombel_a, rombel_b, rombel_c, rombel_d, rombel_e]
    )
    db.flush()

    students = {}
    for rombel in (rombel_a, rombel_b, rombel_c, rombel_d, rombel_e):
        student = Student(
            nisn=f"NISN-{rombel.name}",
            full_name=f"Siswa {rombel.name}",
            gender="L",
            rombel=rombel,
        )
        db.add(student)
        students[rombel.id] = student

    combined = app.teacher(
        "combined", "Guru Gabungan", subjects=[math], homeroom=[rombel_b]
    )
    subject_teacher = app.teacher("subject", "Guru Mapel", subjects=[ipa])
    wali_only = app.teacher(
        "wali", "Guru Wali", subjects=[], homeroom=[rombel_e]
    )
    fallback = app.teacher("fallback", "Guru Fallback", subjects=[ips])
    scheduled_no_pair = app.teacher(
        "scheduled-no-pair", "Guru Tanpa Pair", subjects=[math]
    )
    no_teacher = app._user("no-teacher", Role.GURU, "Guru Tanpa Profil")

    db.add_all(
        [
            ScheduleEvent(
                event_type=ScheduleEventType.KBM,
                title="Matematika A",
                academic_year_id=year.id,
                rombel_id=rombel_a.id,
                subject_id=math.id,
                teacher_id=combined.id,
                day_of_week=0,
                start_time=time(7, 0),
                end_time=time(8, 0),
            ),
            ScheduleEvent(
                event_type=ScheduleEventType.KBM,
                title="IPA C-D",
                academic_year_id=year.id,
                rombel_id=rombel_c.id,
                subject_id=ipa.id,
                teacher_id=subject_teacher.id,
                day_of_week=0,
                start_time=time(8, 0),
                end_time=time(9, 0),
                additional_rombels=[rombel_d],
            ),
        ]
    )
    db.commit()
    return {
        "year": year,
        "math": math,
        "ipa": ipa,
        "ips": ips,
        "rombel_a": rombel_a,
        "rombel_b": rombel_b,
        "rombel_c": rombel_c,
        "rombel_d": rombel_d,
        "rombel_e": rombel_e,
        "students": students,
        "combined": combined,
        "subject_teacher": subject_teacher,
        "wali_only": wali_only,
        "fallback": fallback,
        "scheduled_no_pair": scheduled_no_pair,
        "no_teacher": no_teacher,
    }


def test_admin_context_and_subjects_are_unrestricted(erapo_teacher_app):
    data = _build_fixture(erapo_teacher_app)
    client = erapo_teacher_app.as_user(erapo_teacher_app.admin)

    context = client.get("/api/v1/erapor/context")
    assert context.status_code == 200
    body = context.json()
    assert body["role"] == "ADMIN"
    assert body["is_homeroom_teacher"] is False
    assert body["is_subject_teacher"] is False
    assert len(body["academic_years"]) == 1
    assert len(body["rombels"]) == 5

    subjects = client.get(
        "/api/v1/erapor/subjects", params=_params(data["year"], data["rombel_a"])
    )
    assert subjects.status_code == 200
    assert {item["name"] for item in subjects.json()} == {
        "Matematika",
        "Ilmu Pengetahuan Alam",
        "Ilmu Pengetahuan Sosial",
    }


def test_combined_teacher_gets_homeroom_and_scheduled_scope(erapo_teacher_app):
    data = _build_fixture(erapo_teacher_app)
    teacher = data["combined"].user
    client = erapo_teacher_app.as_user(teacher)

    context = client.get("/api/v1/erapor/context").json()
    assert context["role"] == "GURU"
    assert context["is_homeroom_teacher"] is True
    assert context["is_subject_teacher"] is True
    assert context["subject_names"] == ["Matematika"]
    rombel_names = {item["name"] for item in context["rombels"]}
    assert rombel_names == {"Kelas A", "Kelas B"}
    assert {item["name"] for item in context["rombels"] if item["is_homeroom"]} == {
        "Kelas B"
    }

    homeroom_subjects = client.get(
        "/api/v1/erapor/subjects", params=_params(data["year"], data["rombel_b"])
    )
    assert homeroom_subjects.status_code == 200
    assert {item["name"] for item in homeroom_subjects.json()} == {
        "Matematika",
        "Ilmu Pengetahuan Alam",
        "Ilmu Pengetahuan Sosial",
    }

    scheduled_subjects = client.get(
        "/api/v1/erapor/subjects", params=_params(data["year"], data["rombel_a"])
    )
    assert scheduled_subjects.status_code == 200
    assert [item["name"] for item in scheduled_subjects.json()] == ["Matematika"]

    homeroom_write = client.put(
        "/api/v1/erapor/grades",
        json=_grade_payload(
            data["year"],
            data["rombel_b"],
            data["ips"],
            data["students"][data["rombel_b"].id],
        ),
    )
    assert homeroom_write.status_code == 200
    assert homeroom_write.json()["saved_count"] == 1

    scheduled_write = client.put(
        "/api/v1/erapor/grades",
        json=_grade_payload(
            data["year"],
            data["rombel_a"],
            data["math"],
            data["students"][data["rombel_a"].id],
        ),
    )
    assert scheduled_write.status_code == 200

    forbidden = client.put(
        "/api/v1/erapor/grades",
        json=_grade_payload(
            data["year"],
            data["rombel_a"],
            data["ipa"],
            data["students"][data["rombel_a"].id],
        ),
    )
    assert forbidden.status_code == 403


def test_admin_reads_teacher_grades_and_recent_contexts(erapo_teacher_app):
    data = _build_fixture(erapo_teacher_app)
    teacher = data["combined"].user
    client = erapo_teacher_app.as_user(teacher)

    saved = client.put(
        "/api/v1/erapor/grades",
        json=_grade_payload(
            data["year"],
            data["rombel_b"],
            data["ips"],
            data["students"][data["rombel_b"].id],
        ),
    )
    assert saved.status_code == 200

    admin_client = erapo_teacher_app.as_user(erapo_teacher_app.admin)
    matrix = admin_client.get(
        "/api/v1/erapor/grades",
        params={
            **_params(data["year"], data["rombel_b"]),
            "subject_id": str(data["ips"].id),
        },
    )
    assert matrix.status_code == 200
    assert matrix.json()["students"][0]["final_score"] == 80

    recent = admin_client.get("/api/v1/erapor/grade-contexts")
    assert recent.status_code == 200
    items = recent.json()["items"]
    assert len(items) == 1
    assert items[0]["academic_year_id"] == str(data["year"].id)
    assert items[0]["rombel_id"] == str(data["rombel_b"].id)
    assert items[0]["subject_id"] == str(data["ips"].id)
    assert items[0]["graded_students"] == 1
    assert items[0]["last_updated_at"] is not None

    teacher_client = erapo_teacher_app.as_user(teacher)
    denied = teacher_client.get("/api/v1/erapor/grade-contexts")
    assert denied.status_code == 403


def test_recent_contexts_exclude_blank_and_inactive_students(erapo_teacher_app):
    data = _build_fixture(erapo_teacher_app)
    teacher = data["combined"].user
    student = data["students"][data["rombel_b"].id]
    client = erapo_teacher_app.as_user(teacher)
    saved = client.put(
        "/api/v1/erapor/grades",
        json=_grade_payload(data["year"], data["rombel_b"], data["ips"], student),
    )
    assert saved.status_code == 200
    comment_only = client.put(
        "/api/v1/erapor/grades",
        json={
            **_params(data["year"], data["rombel_b"]),
            "subject_id": str(data["math"].id),
            "entries": [{"student_id": str(student.id), "description": "Catatan saja"}],
        },
    )
    assert comment_only.status_code == 200

    admin_client = erapo_teacher_app.as_user(erapo_teacher_app.admin)
    recent = admin_client.get("/api/v1/erapor/grade-contexts")
    assert recent.status_code == 200
    assert len(recent.json()["items"]) == 1

    student.is_active = False
    erapo_teacher_app.session.commit()
    recent_after = admin_client.get("/api/v1/erapor/grade-contexts")
    assert recent_after.status_code == 200
    assert recent_after.json()["items"] == []


def test_subject_teacher_scope_includes_additional_rombels(erapo_teacher_app):
    data = _build_fixture(erapo_teacher_app)
    client = erapo_teacher_app.as_user(data["subject_teacher"].user)

    context = client.get("/api/v1/erapor/context").json()
    assert context["is_homeroom_teacher"] is False
    assert context["subject_names"] == ["Ilmu Pengetahuan Alam"]
    assert {item["name"] for item in context["rombels"]} == {"Kelas C", "Kelas D"}

    for rombel in (data["rombel_c"], data["rombel_d"]):
        subjects = client.get(
            "/api/v1/erapor/subjects", params=_params(data["year"], rombel)
        )
        assert subjects.status_code == 200
        assert [item["name"] for item in subjects.json()] == [
            "Ilmu Pengetahuan Alam"
        ]

    allowed = client.put(
        "/api/v1/erapor/grades",
        json=_grade_payload(
            data["year"],
            data["rombel_c"],
            data["ipa"],
            data["students"][data["rombel_c"].id],
        ),
    )
    assert allowed.status_code == 200
    assert allowed.json()["cards_created"] == 1

    denied_subject = client.put(
        "/api/v1/erapor/grades",
        json=_grade_payload(
            data["year"],
            data["rombel_c"],
            data["math"],
            data["students"][data["rombel_c"].id],
        ),
    )
    assert denied_subject.status_code == 403

    denied_rombel = client.put(
        "/api/v1/erapor/grades",
        json=_grade_payload(
            data["year"],
            data["rombel_a"],
            data["ipa"],
            data["students"][data["rombel_a"].id],
        ),
    )
    assert denied_rombel.status_code == 403


def test_wali_only_teacher_gets_all_subjects_in_own_class(erapo_teacher_app):
    data = _build_fixture(erapo_teacher_app)
    client = erapo_teacher_app.as_user(data["wali_only"].user)

    context = client.get("/api/v1/erapor/context").json()
    assert context["is_homeroom_teacher"] is True
    assert context["is_subject_teacher"] is False
    assert {item["name"] for item in context["rombels"]} == {"Kelas E"}

    subjects = client.get(
        "/api/v1/erapor/subjects", params=_params(data["year"], data["rombel_e"])
    )
    assert subjects.status_code == 200
    assert {item["name"] for item in subjects.json()} == {
        "Matematika",
        "Ilmu Pengetahuan Alam",
        "Ilmu Pengetahuan Sosial",
    }

    for subject in (data["math"], data["ipa"], data["ips"]):
        response = client.put(
            "/api/v1/erapor/grades",
            json=_grade_payload(
                data["year"],
                data["rombel_e"],
                subject,
                data["students"][data["rombel_e"].id],
            ),
        )
        assert response.status_code == 200

    denied = client.get(
        "/api/v1/erapor/grades",
        params={
            **_params(data["year"], data["rombel_a"]),
            "subject_id": str(data["math"].id),
        },
    )
    assert denied.status_code == 403


def test_unscheduled_subject_opens_all_rombels(erapo_teacher_app):
    data = _build_fixture(erapo_teacher_app)
    client = erapo_teacher_app.as_user(data["fallback"].user)

    context = client.get("/api/v1/erapor/context").json()
    assert context["is_subject_teacher"] is True
    assert len(context["rombels"]) == 5

    subjects = client.get(
        "/api/v1/erapor/subjects", params=_params(data["year"], data["rombel_a"])
    )
    assert subjects.status_code == 200
    assert [item["name"] for item in subjects.json()] == [
        "Ilmu Pengetahuan Sosial"
    ]

    allowed = client.put(
        "/api/v1/erapor/grades",
        json=_grade_payload(
            data["year"],
            data["rombel_a"],
            data["ips"],
            data["students"][data["rombel_a"].id],
        ),
    )
    assert allowed.status_code == 200

    denied = client.put(
        "/api/v1/erapor/grades",
        json=_grade_payload(
            data["year"],
            data["rombel_a"],
            data["math"],
            data["students"][data["rombel_a"].id],
        ),
    )
    assert denied.status_code == 403


def test_assigned_subject_scheduled_for_someone_else_has_no_access(
    erapo_teacher_app,
):
    data = _build_fixture(erapo_teacher_app)
    client = erapo_teacher_app.as_user(data["scheduled_no_pair"].user)

    context = client.get("/api/v1/erapor/context").json()
    assert context["rombels"] == []

    denied = client.get(
        "/api/v1/erapor/grades",
        params={
            **_params(data["year"], data["rombel_a"]),
            "subject_id": str(data["math"].id),
        },
    )
    assert denied.status_code == 403


def test_teacher_without_teacher_profile_has_empty_context(erapo_teacher_app):
    data = _build_fixture(erapo_teacher_app)
    client = erapo_teacher_app.as_user(data["no_teacher"])

    context = client.get("/api/v1/erapor/context")
    assert context.status_code == 200
    assert context.json()["rombels"] == []

    subjects = client.get(
        "/api/v1/erapor/subjects", params=_params(data["year"], data["rombel_a"])
    )
    assert subjects.status_code == 403


def test_teacher_cannot_use_admin_only_erapor_endpoints(erapo_teacher_app):
    data = _build_fixture(erapo_teacher_app)
    client = erapo_teacher_app.as_user(data["combined"].user)
    params = _params(data["year"], data["rombel_a"])

    assert client.get("/api/v1/erapor/profile").status_code == 403
    assert client.get("/api/v1/erapor/paper-settings").status_code == 403
    assert client.get("/api/v1/erapor/cards", params=params).status_code == 403
    assert (
        client.get(
            f"/api/v1/erapor/cards/{data['students'][data['rombel_a'].id].id}/pdf",
            params=params,
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/erapor/cards/{data['students'][data['rombel_a'].id].id}/finalize",
            params=params,
        ).status_code
        == 403
    )

    # The teacher can still read the scoped workspace context.
    assert client.get("/api/v1/erapor/context").status_code == 200
