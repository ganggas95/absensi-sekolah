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
    GradingMode,
    ReportCard,
    ReportCardSubject,
    ReportStatus,
    Role,
    Rombel,
    Semester,
    Student,
    Subject,
    User,
)
from app.services.report_cards import get_card


class HomeroomApp:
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
        self.admin = self._user("homeroom-admin", Role.ADMIN, "Admin Wali")
        self.wali = self._user("homeroom-wali", Role.GURU, "Wali Kelas A")
        self.other_wali = self._user("homeroom-other", Role.GURU, "Wali Kelas B")
        self.guru = self._user("homeroom-guru", Role.GURU, "Guru Tanpa Kelas")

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

    def as_user(self, user: User) -> TestClient:
        app.dependency_overrides[current_user] = lambda: user
        return self.client

    def close(self):
        app.dependency_overrides.clear()
        self.session.close()
        Base.metadata.drop_all(self.engine)
        self.engine.dispose()


@pytest.fixture
def homeroom_app():
    harness = HomeroomApp()
    try:
        yield harness
    finally:
        harness.close()


def _build_fixture(harness: HomeroomApp):
    db = harness.session
    year = AcademicYear(year_name="2098/2099", is_active=True)
    past_year = AcademicYear(year_name="2097/2098")
    rombel_a = Rombel(
        name="Kelas A",
        class_level="VII",
        academic_year=year,
        homeroom_teacher_id=harness.wali.id,
    )
    rombel_b = Rombel(
        name="Kelas B",
        class_level="VII",
        academic_year=year,
        homeroom_teacher_id=harness.other_wali.id,
    )
    rombel_c = Rombel(name="Kelas C", academic_year=year)
    rombel_past = Rombel(
        name="Kelas A Lama",
        academic_year=past_year,
        homeroom_teacher_id=harness.wali.id,
    )
    student_a = Student(nisn="H-0001", full_name="Siswa A", gender="L", rombel=rombel_a)
    student_a_two = Student(
        nisn="H-0002", full_name="Siswa A Dua", gender="P", rombel=rombel_a
    )
    inactive = Student(
        nisn="H-0003",
        full_name="Siswa Nonaktif",
        gender="L",
        rombel=rombel_a,
        is_active=False,
    )
    student_b = Student(nisn="H-0004", full_name="Siswa B", gender="L", rombel=rombel_b)
    subject = Subject(code="H-MTK", name="Matematika Wali")
    db.add_all(
        [
            year,
            past_year,
            rombel_a,
            rombel_b,
            rombel_c,
            rombel_past,
            student_a,
            student_a_two,
            inactive,
            student_b,
            subject,
        ]
    )
    db.commit()
    return {
        "year": year,
        "past_year": past_year,
        "rombel_a": rombel_a,
        "rombel_b": rombel_b,
        "rombel_c": rombel_c,
        "rombel_past": rombel_past,
        "student_a": student_a,
        "student_a_two": student_a_two,
        "inactive": inactive,
        "student_b": student_b,
        "subject": subject,
    }


def _card(harness: HomeroomApp, student: Student, rombel: Rombel, year: AcademicYear):
    card = ReportCard(
        academic_year_id=year.id,
        semester=Semester.GANJIL,
        student_id=student.id,
        rombel_id=rombel.id,
        student_name=student.full_name,
        class_level=rombel.class_level,
        rombel_name=rombel.name,
        grading_mode=GradingMode.K13,
        status=ReportStatus.DRAFT,
    )
    harness.session.add(card)
    harness.session.commit()
    return card


def _params(year: AcademicYear, rombel: Rombel) -> dict:
    return {
        "academic_year_id": str(year.id),
        "semester": "GANJIL",
        "rombel_id": str(rombel.id),
    }


def _payload(year: AcademicYear, rombel: Rombel, **overrides) -> dict:
    payload = {
        **_params(year, rombel),
        "sick_days": 1,
        "permission_days": 2,
        "absent_days": 3,
        "behavior_score": "Sangat Baik",
        "diligence_score": "Baik",
        "neatness_score": "Cukup",
        "homeroom_notes": "Pertahankan semangat belajar.",
    }
    payload.update(overrides)
    return payload


def test_homeroom_context_and_roster_are_scoped(homeroom_app):
    data = _build_fixture(homeroom_app)
    year = data["year"]
    client = homeroom_app.as_user(homeroom_app.wali)

    context = client.get("/api/v1/erapor/homeroom/context")
    assert context.status_code == 200
    body = context.json()
    assert {item["id"] for item in body["rombels"]} == {
        str(data["rombel_a"].id),
        str(data["rombel_past"].id),
    }
    assert {item["id"] for item in body["academic_years"]} == {
        str(year.id),
        str(data["past_year"].id),
    }

    roster = client.get(
        "/api/v1/erapor/homeroom/students",
        params=_params(year, data["rombel_a"]),
    )
    assert roster.status_code == 200
    assert {row["full_name"] for row in roster.json()} == {
        "Siswa A",
        "Siswa A Dua",
    }
    assert all(row["status"] is None for row in roster.json())

    blocked = client.get(
        "/api/v1/erapor/homeroom/students",
        params=_params(year, data["rombel_b"]),
    )
    assert blocked.status_code == 403
    assert (
        client.get(
            "/api/v1/erapor/homeroom/students",
            params=_params(year, data["rombel_c"]),
        ).status_code
        == 403
    )

    # Homeroom access follows the assignment directly, without requiring an
    # active Teacher profile.
    assert (
        homeroom_app.as_user(homeroom_app.guru)
        .get("/api/v1/erapor/homeroom/context")
        .json()["rombels"]
        == []
    )

    admin_context = (
        homeroom_app.as_user(homeroom_app.admin)
        .get("/api/v1/erapor/homeroom/context")
        .json()
    )
    assert {item["id"] for item in admin_context["rombels"]} == {
        str(data["rombel_a"].id),
        str(data["rombel_b"].id),
        str(data["rombel_c"].id),
        str(data["rombel_past"].id),
    }


def test_homeroom_saves_owned_fields_without_touching_subjects(homeroom_app):
    data = _build_fixture(homeroom_app)
    year = data["year"]
    rombel = data["rombel_a"]
    student = data["student_a"]
    card = _card(homeroom_app, student, rombel, year)
    homeroom_app.session.add(
        ReportCardSubject(
            report_card_id=card.id,
            subject_id=data["subject"].id,
            subject_name=data["subject"].name,
            final_score=88,
            predicate="A",
        )
    )
    homeroom_app.session.commit()
    client = homeroom_app.as_user(homeroom_app.wali)

    saved = client.put(
        f"/api/v1/erapor/homeroom/students/{student.id}",
        json=_payload(year, rombel),
    )
    assert saved.status_code == 200
    body = saved.json()
    assert body["sick_days"] == 1
    assert body["permission_days"] == 2
    assert body["absent_days"] == 3
    assert body["behavior_score"] == "Sangat Baik"
    assert body["diligence_score"] == "Baik"
    assert body["neatness_score"] == "Cukup"
    assert body["homeroom_notes"] == "Pertahankan semangat belajar."

    homeroom_app.session.expire_all()
    stored = get_card(homeroom_app.session, student.id, year.id, Semester.GANJIL)
    assert stored is not None
    assert stored.id == card.id
    assert len(stored.subjects) == 1
    assert float(stored.subjects[0].final_score) == 88

    # A later save only changes homeroom-owned fields.
    updated = client.put(
        f"/api/v1/erapor/homeroom/students/{student.id}",
        json=_payload(
            year,
            rombel,
            sick_days=0,
            permission_days=1,
            absent_days=0,
            behavior_score="Kurang",
            homeroom_notes="",
        ),
    )
    assert updated.status_code == 200
    assert updated.json()["behavior_score"] == "Kurang"
    assert updated.json()["homeroom_notes"] == ""
    stored = get_card(homeroom_app.session, student.id, year.id, Semester.GANJIL)
    assert len(stored.subjects) == 1
    assert float(stored.subjects[0].final_score) == 88

    # A student without a report card gets a DRAFT card only when saved.
    without_card = data["student_a_two"]
    assert (
        get_card(homeroom_app.session, without_card.id, year.id, Semester.GANJIL)
        is None
    )
    created = client.put(
        f"/api/v1/erapor/homeroom/students/{without_card.id}",
        json=_payload(year, rombel),
    )
    assert created.status_code == 200
    assert created.json()["status"] == "DRAFT"
    assert created.json()["card_id"] is not None
    stored = get_card(homeroom_app.session, without_card.id, year.id, Semester.GANJIL)
    assert stored is not None
    assert stored.status == ReportStatus.DRAFT
    assert stored.subjects == []


def test_homeroom_validates_access_status_and_values(homeroom_app):
    data = _build_fixture(homeroom_app)
    year = data["year"]
    rombel = data["rombel_a"]
    client = homeroom_app.as_user(homeroom_app.wali)
    target = data["student_a_two"]
    endpoint = f"/api/v1/erapor/homeroom/students/{target.id}"

    invalid_rating = client.put(
        endpoint, json=_payload(year, rombel, behavior_score="A")
    )
    assert invalid_rating.status_code == 422
    assert get_card(homeroom_app.session, target.id, year.id, Semester.GANJIL) is None

    assert (
        client.put(endpoint, json=_payload(year, rombel, sick_days=-1)).status_code
        == 422
    )
    assert (
        client.put(endpoint, json=_payload(year, rombel, absent_days=366)).status_code
        == 422
    )
    assert (
        client.put(
            endpoint, json=_payload(year, rombel, homeroom_notes="x" * 2001)
        ).status_code
        == 422
    )

    # Not a member of the selected class, inactive, or not a homeroom teacher.
    assert (
        client.put(
            f"/api/v1/erapor/homeroom/students/{data['student_b'].id}",
            json=_payload(year, rombel),
        ).status_code
        == 422
    )
    assert (
        client.put(
            f"/api/v1/erapor/homeroom/students/{data['inactive'].id}",
            json=_payload(year, rombel),
        ).status_code
        == 422
    )
    assert (
        homeroom_app.as_user(homeroom_app.guru)
        .put(endpoint, json=_payload(year, rombel))
        .status_code
        == 403
    )

    # Final cards are locked even for their homeroom teacher.
    homeroom_app.as_user(homeroom_app.wali)
    final_card = _card(homeroom_app, target, rombel, year)
    final_card.status = ReportStatus.FINAL
    homeroom_app.session.commit()
    assert client.put(endpoint, json=_payload(year, rombel)).status_code == 409

    # A card recorded under another class cannot be edited from this class.
    conflict_student = data["student_a"]
    _card(homeroom_app, conflict_student, data["rombel_b"], year)
    conflict_roster = client.get(
        "/api/v1/erapor/homeroom/students", params=_params(year, rombel)
    )
    conflict_row = next(
        row
        for row in conflict_roster.json()
        if row["student_id"] == str(conflict_student.id)
    )
    assert conflict_row["rombel_conflict"] is True
    assert (
        client.put(
            f"/api/v1/erapor/homeroom/students/{conflict_student.id}",
            json=_payload(year, rombel),
        ).status_code
        == 409
    )


def test_personality_choices_keep_untouched_legacy_value(homeroom_app):
    data = _build_fixture(homeroom_app)
    year = data["year"]
    rombel = data["rombel_a"]
    student = data["student_a"]
    card = _card(homeroom_app, student, rombel, year)
    card.behavior_score = "A"
    card.diligence_score = "B"
    card.neatness_score = "A"
    homeroom_app.session.commit()

    client = homeroom_app.as_user(homeroom_app.wali)
    endpoint = f"/api/v1/erapor/homeroom/students/{student.id}"
    preserved = client.put(
        endpoint,
        json=_payload(
            year,
            rombel,
            behavior_score="A",
            diligence_score="B",
            neatness_score="A",
        ),
    )
    assert preserved.status_code == 200
    assert preserved.json()["behavior_score"] == "A"

    replaced = client.put(
        endpoint,
        json=_payload(
            year,
            rombel,
            behavior_score="Baik",
            diligence_score="B",
            neatness_score="A",
        ),
    )
    assert replaced.status_code == 200
    assert replaced.json()["behavior_score"] == "Baik"
    assert (
        client.put(
            endpoint, json=_payload(year, rombel, behavior_score="A+")
        ).status_code
        == 422
    )

    # The admin editor accepts an untouched legacy field, but rejects new
    # values outside the four allowed ratings.
    admin = homeroom_app.as_user(homeroom_app.admin)
    legacy_save = admin.put(
        f"/api/v1/erapor/cards/{student.id}",
        params={
            "academic_year_id": str(year.id),
            "semester": "GANJIL",
        },
        json={"neatness_score": "A"},
    )
    assert legacy_save.status_code == 200
    assert legacy_save.json()["neatness_score"] == "A"
    invalid_save = admin.put(
        f"/api/v1/erapor/cards/{student.id}",
        params={
            "academic_year_id": str(year.id),
            "semester": "GANJIL",
        },
        json={"neatness_score": "A+"},
    )
    assert invalid_save.status_code == 422


def test_homeroom_teacher_can_review_pdf_for_owned_class_only(homeroom_app):
    data = _build_fixture(homeroom_app)
    year = data["year"]
    student = data["student_a"]
    _card(homeroom_app, student, data["rombel_a"], year)
    params = {
        "academic_year_id": str(year.id),
        "semester": "GANJIL",
    }
    endpoint = f"/api/v1/erapor/cards/{student.id}/pdf"

    client = homeroom_app.as_user(homeroom_app.wali)
    own = client.get(endpoint, params=params)
    assert own.status_code == 200
    assert own.content.startswith(b"%PDF-")
    assert "attachment" in own.headers["content-disposition"]

    assert (
        homeroom_app.as_user(homeroom_app.other_wali)
        .get(endpoint, params=params)
        .status_code
        == 403
    )
    assert (
        homeroom_app.as_user(homeroom_app.guru).get(endpoint, params=params).status_code
        == 403
    )
    assert (
        homeroom_app.as_user(homeroom_app.admin)
        .get(endpoint, params=params)
        .status_code
        == 200
    )

    # A class owner still gets 404 until the student's report card exists.
    missing = client.get(
        f"/api/v1/erapor/cards/{data['student_a_two'].id}/pdf", params=params
    )
    assert missing.status_code == 404
