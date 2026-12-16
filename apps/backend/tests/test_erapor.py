from datetime import date, time
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.platypus import Paragraph, Table
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.deps import current_user
from app.main import app
from app.models import (
    AcademicYear,
    Extracurricular,
    ExtracurricularParticipant,
    GradingMode,
    Role,
    ReportCard,
    ReportCardExtracurricular,
    ReportCardSubject,
    ReportStatus,
    Rombel,
    ScheduleEvent,
    ScheduleEventType,
    SchoolHeadmaster,
    SchoolProfile,
    Student,
    Subject,
    Teacher,
    User,
)
from app.services.attendance_records import local_today
from app.services.report_cards import (
    CAMBRIA_BOLD_FONT,
    CAMBRIA_FONT,
    CAMBRIA_FONT_PATH,
    GRADE_TABLE_CELL_PADDING,
    GRADE_TABLE_HEADER_FONT_SIZE,
    K13_GRADE_HEADERS,
    K13_GRADE_WIDTHS,
    KKM_BODY_FONT_SIZE,
    KKM_BODY_LEADING,
    KKM_GRADE_WIDTHS,
    MERDEKA_GRADE_HEADERS,
    MERDEKA_GRADE_WIDTHS,
    _card_flowables,
    _kkm_card_flowables,
    _kkm_page_two,
    _kkm_styles,
    _kkm_subject_row,
    create_report_card_pdf,
    register_report_card_fonts,
    resolve_headmaster_name,
)
from app.services.number_words import score_to_words
from app.services.report_paper import build_report_paper
from app.services.school_profile import SchoolBranding


def assert_uses_cambria(content: bytes) -> None:
    assert b"Cambria" in content
    assert b"Helvetica" not in content


def test_erapor_font_asset_is_registered():
    register_report_card_fonts()
    # Calling twice must stay idempotent for batch generation.
    register_report_card_fonts()
    assert CAMBRIA_FONT_PATH.is_file()
    registered = set(pdfmetrics.getRegisteredFontNames())
    assert {CAMBRIA_FONT, CAMBRIA_BOLD_FONT} <= registered


def test_erapor_pdf_headers_fit_their_columns():
    register_report_card_fonts()
    for headers, widths in (
        (K13_GRADE_HEADERS, K13_GRADE_WIDTHS),
        (MERDEKA_GRADE_HEADERS, MERDEKA_GRADE_WIDTHS),
    ):
        assert sum(widths) == pytest.approx(180 * mm)
        for header, width in zip(headers, widths):
            text_width = stringWidth(
                header, CAMBRIA_BOLD_FONT, GRADE_TABLE_HEADER_FONT_SIZE
            )
            assert text_width + 2 * GRADE_TABLE_CELL_PADDING <= width


def test_erapor_grades_cards_finalize_pdf_and_rbac():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine, autoflush=False, autocommit=False)()
    admin = User(
        id=uuid4(),
        username="erapor-admin",
        hashed_password="unused",
        full_name="Admin E-Rapor",
        role=Role.ADMIN,
    )
    guru_user = User(
        id=uuid4(),
        username="erapor-guru",
        hashed_password="unused",
        full_name="Guru E-Rapor",
        role=Role.GURU,
    )
    year = AcademicYear(year_name="2099/2100", is_active=True)
    teacher = Teacher(user_id=guru_user.id, nip="ER-001")
    rombel = Rombel(name="Kelas 8A", academic_year_id=year.id)
    subject = Subject(code="ER-MTK", name="Matematika E-Rapor")
    subject_two = Subject(code="ER-IPA", name="IPA E-Rapor")
    students = [
        Student(nisn="ER-0001", full_name="Siswa E-Rapor Satu", gender="L"),
        Student(nisn="ER-0002", full_name="Siswa E-Rapor Dua", gender="P"),
    ]
    session.add_all([admin, guru_user, year, teacher, subject, subject_two])
    session.flush()
    rombel = Rombel(name="Kelas 8A", academic_year_id=year.id)
    session.add(rombel)
    session.flush()
    for student in students:
        student.rombel_id = rombel.id
        session.add(student)
    session.flush()
    session.add(
        ScheduleEvent(
            event_type=ScheduleEventType.KBM,
            title="KBM E-Rapor",
            academic_year_id=year.id,
            rombel_id=rombel.id,
            subject_id=subject.id,
            teacher_id=teacher.id,
            day_of_week=0,
            start_time=time(8),
            end_time=time(9),
        )
    )
    session.add(
        SchoolProfile(
            id=1,
            name="SMPI E-Rapor",
            short_name="SMPI",
            address="Jl. Rapor",
            city="Makassar",
            npsn="12345678",
        )
    )
    session.add(
        SchoolHeadmaster(
            name="Kepala E-Rapor",
            start_date=date(2020, 7, 1),
            end_date=None,
        )
    )
    session.commit()

    def override_get_db():
        yield session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[current_user] = lambda: admin
    client = TestClient(app)
    try:
        profile = client.get("/api/v1/erapor/profile")
        assert profile.status_code == 200
        assert profile.json()["school_name"] == "SMPI E-Rapor"
        assert profile.json()["current_headmaster_name"] == "Kepala E-Rapor"
        rule = profile.json()["predicate_rule"]
        assert rule["type"] == "KKM_OFFSET"
        assert rule["a_offset"] == 10
        assert rule["b_offset"] == 0
        assert rule["c_offset"] == -10
        assert rule["fallback"][-1] == {"min": 0, "label": "D"}
        assert rule["interval_rule"] == {
            "type": "KKM_INTERVAL",
            "rounding": "INTEGER_HALF_UP",
        }
        admin_context = client.get("/api/v1/erapor/context")
        assert admin_context.status_code == 200
        assert admin_context.json()["predicate_rule"] == rule
        paper = profile.json()["paper"]
        assert paper["size"] == "A4"
        assert paper["margin"] == "NORMAL"
        assert paper["content_width_mm"] == 180

        paper_settings = client.get("/api/v1/erapor/paper-settings")
        assert paper_settings.status_code == 200
        assert paper_settings.json()["size"] == "A4"

        saved_paper = client.put(
            "/api/v1/erapor/paper-settings",
            json={
                "size": "F4",
                "margin": "NARROW",
                "custom_width_mm": 215,
                "custom_height_mm": 330,
            },
        )
        assert saved_paper.status_code == 200
        assert saved_paper.json()["size"] == "F4"
        assert saved_paper.json()["margin"] == "NARROW"
        assert saved_paper.json()["page_width_mm"] == 215
        assert saved_paper.json()["content_width_mm"] == 195

        invalid_paper = client.put(
            "/api/v1/erapor/paper-settings",
            json={
                "size": "CUSTOM",
                "margin": "NORMAL",
                "custom_width_mm": 205,
                "custom_height_mm": 330,
            },
        )
        assert invalid_paper.status_code == 422

        subjects = client.get(
            "/api/v1/erapor/subjects",
            params={
                "academic_year_id": str(year.id),
                "rombel_id": str(rombel.id),
                "semester": "GANJIL",
            },
        )
        assert subjects.status_code == 200
        subject_options = {item["name"]: item for item in subjects.json()}
        assert subject_options["Matematika E-Rapor"]["in_schedule"] is True
        assert subject_options["IPA E-Rapor"]["in_schedule"] is False

        matrix = client.get(
            "/api/v1/erapor/grades",
            params={
                "academic_year_id": str(year.id),
                "semester": "GANJIL",
                "rombel_id": str(rombel.id),
                "subject_id": str(subject.id),
            },
        )
        assert matrix.status_code == 200
        assert len(matrix.json()["students"]) == 2

        saved = client.put(
            "/api/v1/erapor/grades",
            json={
                "academic_year_id": str(year.id),
                "semester": "GANJIL",
                "rombel_id": str(rombel.id),
                "subject_id": str(subject.id),
                "entries": [
                    {
                        "student_id": str(students[0].id),
                        "knowledge_score": 85,
                        "skills_score": 80,
                        "description": "Baik",
                    },
                    {
                        "student_id": str(students[1].id),
                        "knowledge_score": 75,
                        "skills_score": 70,
                    },
                ],
            },
        )
        assert saved.status_code == 200
        assert saved.json()["saved_count"] == 2
        assert saved.json()["cards_created"] == 2

        matrix = client.get(
            "/api/v1/erapor/grades",
            params={
                "academic_year_id": str(year.id),
                "semester": "GANJIL",
                "rombel_id": str(rombel.id),
                "subject_id": str(subject.id),
            },
        )
        rows = {row["student_id"]: row for row in matrix.json()["students"]}
        assert rows[str(students[0].id)]["final_score"] == 82.5
        assert rows[str(students[0].id)]["predicate"] == "B"

        # With an explicit KKM the predicate is relative to that KKM:
        # KKM 70 => A >= 80, B >= 70, C >= 60, D < 60.
        with_kkm = client.put(
            "/api/v1/erapor/grades",
            json={
                "academic_year_id": str(year.id),
                "semester": "GANJIL",
                "rombel_id": str(rombel.id),
                "subject_id": str(subject.id),
                "kkm": 70,
                "entries": [
                    {
                        "student_id": str(students[0].id),
                        "knowledge_score": 85,
                        "skills_score": 80,
                    },
                    {
                        "student_id": str(students[1].id),
                        "knowledge_score": 75,
                        "skills_score": 70,
                    },
                ],
            },
        )
        assert with_kkm.status_code == 200
        matrix = client.get(
            "/api/v1/erapor/grades",
            params={
                "academic_year_id": str(year.id),
                "semester": "GANJIL",
                "rombel_id": str(rombel.id),
                "subject_id": str(subject.id),
            },
        )
        rows = {row["student_id"]: row for row in matrix.json()["students"]}
        assert rows[str(students[0].id)]["predicate"] == "A"
        assert rows[str(students[1].id)]["predicate"] == "B"
        assert matrix.json()["kkm"] == 70
        assert matrix.json()["interval_length"] is None

        # KKM 60 + interval 13.3 -> C <= 73, B <= 87, A > 87.
        with_interval = client.put(
            "/api/v1/erapor/grades",
            json={
                "academic_year_id": str(year.id),
                "semester": "GANJIL",
                "rombel_id": str(rombel.id),
                "subject_id": str(subject.id),
                "kkm": 60,
                "interval_length": 13.3,
                "entries": [
                    {
                        "student_id": str(students[0].id),
                        "knowledge_score": 85,
                        "skills_score": 80,
                    },
                    {
                        "student_id": str(students[1].id),
                        "knowledge_score": 75,
                        "skills_score": 70,
                    },
                ],
            },
        )
        assert with_interval.status_code == 200
        matrix = client.get(
            "/api/v1/erapor/grades",
            params={
                "academic_year_id": str(year.id),
                "semester": "GANJIL",
                "rombel_id": str(rombel.id),
                "subject_id": str(subject.id),
            },
        )
        rows = {row["student_id"]: row for row in matrix.json()["students"]}
        assert matrix.json()["interval_length"] == 13.3
        assert rows[str(students[0].id)]["predicate"] == "B"
        assert rows[str(students[1].id)]["predicate"] == "C"

        for invalid_interval in (0, 13.333, 100.01):
            rejected_interval = client.put(
                "/api/v1/erapor/grades",
                json={
                    "academic_year_id": str(year.id),
                    "semester": "GANJIL",
                    "rombel_id": str(rombel.id),
                    "subject_id": str(subject.id),
                    "interval_length": invalid_interval,
                    "entries": [
                        {
                            "student_id": str(students[0].id),
                            "final_score": 80,
                        }
                    ],
                },
            )
            assert rejected_interval.status_code == 422

        # Saving without an interval returns the subject to the legacy KKM rule.
        restored = client.put(
            "/api/v1/erapor/grades",
            json={
                "academic_year_id": str(year.id),
                "semester": "GANJIL",
                "rombel_id": str(rombel.id),
                "subject_id": str(subject.id),
                "kkm": 70,
                "entries": [
                    {
                        "student_id": str(students[0].id),
                        "knowledge_score": 85,
                        "skills_score": 80,
                    },
                    {
                        "student_id": str(students[1].id),
                        "knowledge_score": 75,
                        "skills_score": 70,
                    },
                ],
            },
        )
        assert restored.status_code == 200
        matrix = client.get(
            "/api/v1/erapor/grades",
            params={
                "academic_year_id": str(year.id),
                "semester": "GANJIL",
                "rombel_id": str(rombel.id),
                "subject_id": str(subject.id),
            },
        )
        assert matrix.json()["interval_length"] is None

        card = (
            session.query(ReportCard)
            .filter(ReportCard.student_id == students[0].id)
            .one()
        )
        assert card.headmaster_name is None
        assert resolve_headmaster_name(session, card) == "Kepala E-Rapor"
        draft_pdf = client.get(
            f"/api/v1/erapor/cards/{students[0].id}/pdf",
            params={
                "academic_year_id": str(year.id),
                "semester": "GANJIL",
            },
        )
        assert draft_pdf.status_code == 200
        assert draft_pdf.content.startswith(b"%PDF-")
        assert b"/MediaBox [ 0 0 609" in draft_pdf.content
        assert_uses_cambria(draft_pdf.content)

        invalid = client.put(
            "/api/v1/erapor/grades",
            json={
                "academic_year_id": str(year.id),
                "semester": "GANJIL",
                "rombel_id": str(rombel.id),
                "subject_id": str(subject.id),
                "entries": [
                    {
                        "student_id": str(students[1].id),
                        "knowledge_score": 101,
                    }
                ],
            },
        )
        assert invalid.status_code == 422

        cards = client.get(
            "/api/v1/erapor/cards",
            params={
                "academic_year_id": str(year.id),
                "semester": "GANJIL",
                "rombel_id": str(rombel.id),
            },
        )
        assert cards.status_code == 200
        assert cards.json()["total"] == 2

        detail = client.get(
            f"/api/v1/erapor/cards/{students[0].id}",
            params={
                "academic_year_id": str(year.id),
                "semester": "GANJIL",
            },
        )
        assert detail.status_code == 200
        assert detail.json()["subject_count"] == 1
        assert detail.json()["average_score"] == 82.5

        updated = client.put(
            f"/api/v1/erapor/cards/{students[0].id}",
            params={
                "academic_year_id": str(year.id),
                "semester": "GANJIL",
            },
            json={
                "rombel_id": str(rombel.id),
                "homeroom_notes": "Tingkatkan belajar",
                "sick_days": 1,
                "permission_days": 2,
                "absent_days": 0,
                "subjects": [
                    {
                        "subject_id": str(subject.id),
                        "knowledge_score": 90,
                        "skills_score": 88,
                    },
                    {
                        "subject_id": str(subject_two.id),
                        "final_score": 80,
                        "description": "Cukup baik",
                    },
                ],
            },
        )
        assert updated.status_code == 200
        assert updated.json()["subject_count"] == 2

        finalized = client.post(
            f"/api/v1/erapor/cards/{students[0].id}/finalize",
            params={
                "academic_year_id": str(year.id),
                "semester": "GANJIL",
            },
        )
        assert finalized.status_code == 200
        assert finalized.json()["status"] == "FINAL"
        assert finalized.json()["headmaster_name"] == "Kepala E-Rapor"

        pdf = client.get(
            f"/api/v1/erapor/cards/{students[0].id}/pdf",
            params={
                "academic_year_id": str(year.id),
                "semester": "GANJIL",
            },
        )
        assert pdf.status_code == 200
        assert pdf.content.startswith(b"%PDF-")
        assert pdf.headers["cache-control"] == "private, no-store"
        assert_uses_cambria(pdf.content)

        blocked = client.put(
            "/api/v1/erapor/grades",
            json={
                "academic_year_id": str(year.id),
                "semester": "GANJIL",
                "rombel_id": str(rombel.id),
                "subject_id": str(subject.id),
                "entries": [
                    {
                        "student_id": str(students[0].id),
                        "knowledge_score": 95,
                        "skills_score": 95,
                    }
                ],
            },
        )
        assert blocked.status_code == 409

        reopened = client.post(
            f"/api/v1/erapor/cards/{students[0].id}/reopen",
            params={
                "academic_year_id": str(year.id),
                "semester": "GANJIL",
            },
        )
        assert reopened.status_code == 200
        assert reopened.json()["status"] == "DRAFT"

        second_finalized = client.post(
            f"/api/v1/erapor/cards/{students[1].id}/finalize",
            params={
                "academic_year_id": str(year.id),
                "semester": "GANJIL",
            },
        )
        assert second_finalized.status_code == 200

        first_finalized = client.post(
            f"/api/v1/erapor/cards/{students[0].id}/finalize",
            params={
                "academic_year_id": str(year.id),
                "semester": "GANJIL",
            },
        )
        assert first_finalized.status_code == 200

        batch = client.post(
            "/api/v1/erapor/batch-pdf",
            json={
                "academic_year_id": str(year.id),
                "semester": "GANJIL",
                "rombel_id": str(rombel.id),
            },
        )
        assert batch.status_code == 200
        assert batch.content.startswith(b"%PDF-")
        assert_uses_cambria(batch.content)

        delete_final = client.delete(
            f"/api/v1/erapor/cards/{students[0].id}",
            params={
                "academic_year_id": str(year.id),
                "semester": "GANJIL",
            },
        )
        assert delete_final.status_code == 409

        app.dependency_overrides[current_user] = lambda: guru_user
        assert (
            client.get(
                "/api/v1/erapor/profile",
                params={},
            ).status_code
            == 403
        )
        assert client.get("/api/v1/erapor/paper-settings").status_code == 403
        guru_context = client.get("/api/v1/erapor/context")
        assert guru_context.status_code == 200
        assert guru_context.json()["rombels"] == []
        assert guru_context.json()["predicate_rule"] == rule
        assert (
            client.get(
                "/api/v1/erapor/subjects",
                params={
                    "academic_year_id": str(year.id),
                    "rombel_id": str(rombel.id),
                    "semester": "GANJIL",
                },
            ).status_code
            == 403
        )
        assert (
            client.get(
                "/api/v1/erapor/grades",
                params={
                    "academic_year_id": str(year.id),
                    "semester": "GANJIL",
                    "rombel_id": str(rombel.id),
                    "subject_id": str(subject.id),
                },
            ).status_code
            == 403
        )
        assert (
            client.put(
                "/api/v1/erapor/grades",
                json={
                    "academic_year_id": str(year.id),
                    "semester": "GANJIL",
                    "rombel_id": str(rombel.id),
                    "subject_id": str(subject.id),
                    "entries": [
                        {
                            "student_id": str(students[0].id),
                            "final_score": 80,
                        }
                    ],
                },
            ).status_code
            == 403
        )
        assert (
            client.put(
                "/api/v1/erapor/paper-settings",
                json={
                    "size": "A4",
                    "margin": "NORMAL",
                    "custom_width_mm": 210,
                    "custom_height_mm": 297,
                },
            ).status_code
            == 403
        )
        assert (
            client.get(
                f"/api/v1/erapor/cards/{students[0].id}/pdf",
                params={
                    "academic_year_id": str(year.id),
                    "semester": "GANJIL",
                },
            ).status_code
            == 403
        )
    finally:
        client.close()
        app.dependency_overrides.clear()
        session.close()
        Base.metadata.drop_all(engine)
        engine.dispose()


def test_erapor_kkm_report_data_extracurricular_and_two_page_pdf():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine, autoflush=False, autocommit=False)()
    admin = User(
        id=uuid4(),
        username="kkm-admin",
        hashed_password="unused",
        full_name="Admin KKM",
        role=Role.ADMIN,
    )
    teacher_user = User(
        id=uuid4(),
        username="kkm-teacher",
        hashed_password="unused",
        full_name="Putri Wali Kelas",
        role=Role.GURU,
    )
    year = AcademicYear(year_name="2026/2027", is_active=True)
    subject = Subject(
        code="KKM-MTK",
        name="Matematika KKM",
        category="PILIHAN",
        sort_order=2,
        default_kkm=70,
        default_interval_length=13.3,
    )
    subject_without_kkm = Subject(
        code="KKM-IPA",
        name="IPA KKM",
        category="WAJIB",
        sort_order=1,
        default_kkm=None,
    )
    session.add_all([admin, teacher_user, year, subject, subject_without_kkm])
    session.flush()
    teacher = Teacher(user_id=teacher_user.id, nip="NIP-WALI")
    rombel = Rombel(
        name="VII A",
        class_level="VII (Tujuh)",
        academic_year_id=year.id,
        homeroom_teacher_id=teacher_user.id,
    )
    session.add_all([teacher, rombel])
    session.flush()
    student = Student(
        nis="0013",
        nisn="3132406734",
        full_name="Dwiq Santika",
        parent_name="Orang Tua Dwiq",
        gender="L",
        rombel_id=rombel.id,
    )
    other_student = Student(
        nis="0014",
        nisn="3132406735",
        full_name="Siswa KKM Lain",
        gender="P",
        rombel_id=rombel.id,
    )
    session.add_all([student, other_student])
    profile = SchoolProfile(
        id=1,
        name="SMP Islam Bina Cendekia Aqwam",
        foundation_name="Yayasan Bina Cendekia Aqwam",
        accreditation_status="A",
        accreditation_number="123",
        website="-",
        email="smp@example.com",
        phone="0852",
        report_place="Gitak Demung",
        address="Dusun Gitak Demung",
        city="Gangga",
        npsn="12345678",
    )
    session.add(profile)
    master_extracurricular = Extracurricular(
        academic_year_id=year.id,
        name="Tajwid",
        sort_order=1,
        is_active=True,
    )
    session.add(master_extracurricular)
    session.flush()
    session.add(
        ExtracurricularParticipant(
            extracurricular_id=master_extracurricular.id,
            student_id=student.id,
        )
    )
    session.add(
        SchoolHeadmaster(
            name="Khairul Arifin",
            nip="NIP-KEPSEK",
            start_date=date(2020, 7, 1),
            end_date=None,
        )
    )
    session.commit()

    def override_get_db():
        yield session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[current_user] = lambda: admin
    client = TestClient(app)
    try:
        settings = client.put(
            "/api/v1/erapor/settings",
            params={"academic_year_id": str(year.id)},
            json={
                "grading_mode": "KKM",
                "paper": {
                    "size": "A4",
                    "margin": "NORMAL",
                    "custom_width_mm": 210,
                    "custom_height_mm": 297,
                },
            },
        )
        assert settings.status_code == 200

        created = client.put(
            f"/api/v1/erapor/cards/{student.id}",
            params={
                "academic_year_id": str(year.id),
                "semester": "GANJIL",
            },
            json={
                "rombel_id": str(rombel.id),
                "grading_mode": "KKM",
                "homeroom_notes": "Tingkatkan prestasi",
                "behavior_score": "Sangat Baik",
                "diligence_score": "Baik",
                "neatness_score": "Cukup",
                "extracurriculars": [
                    {
                        "extracurricular_id": str(master_extracurricular.id),
                        "score": "B",
                        "description": "Aktif dalam kegiatan ekstrakurikuler ini",
                    }
                ],
                "subjects": [
                    {
                        "subject_id": str(subject.id),
                        "kkm": 70,
                        "final_score": 80,
                    }
                ],
            },
        )
        assert created.status_code == 200
        data = created.json()
        assert data["grading_mode"] == "KKM"
        assert data["nis"] == "0013"
        assert data["class_level"] == "VII (Tujuh)"
        assert data["parent_name"] == "Orang Tua Dwiq"
        assert data["report_place"] == "Gitak Demung"
        assert data["report_date"] is None
        assert data["total_score"] == 80
        assert data["average_score"] == 80
        assert data["class_rank"] == 1
        assert data["class_size"] == 2
        assert data["subjects"][0]["kkm"] == 70
        assert data["subjects"][0]["interval_length"] == 13.3
        assert data["subjects"][0]["category"] == "PILIHAN"
        assert data["extracurriculars"][0]["name"] == "Tajwid"
        assert data["extracurriculars"][0]["extracurricular_id"] == str(
            master_extracurricular.id
        )

        student.parent_name = "Orang Tua Baru"
        profile.report_place = "Tempat Baru"
        # Simulate a stale DRAFT predicate: finalization must recompute it from
        # the KKM before locking the snapshot.
        stored_card = (
            session.query(ReportCard)
            .filter(ReportCard.student_id == student.id)
            .one()
        )
        stored_card.subjects[0].predicate = "D"
        session.commit()

        draft_after_parent_update = client.get(
            f"/api/v1/erapor/cards/{student.id}",
            params={
                "academic_year_id": str(year.id),
                "semester": "GANJIL",
            },
        )
        assert draft_after_parent_update.status_code == 200
        assert draft_after_parent_update.json()["parent_name"] == "Orang Tua Baru"

        finalized = client.post(
            f"/api/v1/erapor/cards/{student.id}/finalize",
            params={
                "academic_year_id": str(year.id),
                "semester": "GANJIL",
            },
        )
        assert finalized.status_code == 200
        final_data = finalized.json()
        assert final_data["status"] == "FINAL"
        assert final_data["headmaster_name"] == "Khairul Arifin"
        assert final_data["headmaster_nip"] == "NIP-KEPSEK"
        assert final_data["homeroom_teacher_nip"] == "NIP-WALI"
        assert final_data["parent_name"] == "Orang Tua Baru"
        assert final_data["report_place"] == "Tempat Baru"
        assert final_data["report_date"] == local_today().isoformat()
        assert final_data["subjects"][0]["predicate"] == "C"

        # FINAL keeps the paper snapshot even after the year settings change.
        session.refresh(stored_card)
        assert stored_card.paper_size == "A4"
        changed_paper = client.put(
            "/api/v1/erapor/settings",
            params={"academic_year_id": str(year.id)},
            json={
                "grading_mode": "KKM",
                "paper": {
                    "size": "F4",
                    "margin": "NARROW",
                    "custom_width_mm": 215,
                    "custom_height_mm": 330,
                },
            },
        )
        assert changed_paper.status_code == 200

        pdf = client.get(
            f"/api/v1/erapor/cards/{student.id}/pdf",
            params={
                "academic_year_id": str(year.id),
                "semester": "GANJIL",
            },
        )
        assert pdf.status_code == 200
        assert pdf.content.startswith(b"%PDF-")
        assert b"/Count 1" in pdf.content
        assert_uses_cambria(pdf.content)

        missing_kkm = client.put(
            f"/api/v1/erapor/cards/{other_student.id}",
            params={
                "academic_year_id": str(year.id),
                "semester": "GANJIL",
            },
            json={
                "rombel_id": str(rombel.id),
                "grading_mode": "KKM",
                "subjects": [
                    {
                        "subject_id": str(subject_without_kkm.id),
                        "final_score": 70,
                    }
                ],
            },
        )
        assert missing_kkm.status_code == 200
        rejected = client.post(
            f"/api/v1/erapor/cards/{other_student.id}/finalize",
            params={
                "academic_year_id": str(year.id),
                "semester": "GANJIL",
            },
        )
        assert rejected.status_code == 422
        assert "KKM" in rejected.json()["detail"]
    finally:
        client.close()
        app.dependency_overrides.clear()
        session.close()
        Base.metadata.drop_all(engine)
        engine.dispose()


def _full_kkm_card(description: str | None) -> ReportCard:
    year = AcademicYear(year_name="2026/2027", is_active=True)
    card = ReportCard(
        id=uuid4(),
        academic_year=year,
        semester="GANJIL",
        student_name="DWIQ SANTIKA",
        nis="0013",
        nisn="3132406734",
        class_level="VII (Tujuh)",
        rombel_name="VII A",
        parent_name="Orang Tua",
        homeroom_teacher_name="Putri Wali Kelas",
        headmaster_name="Khairul Arifin",
        report_place="Gitak Demung",
        grading_mode=GradingMode.KKM,
        report_date=date(2026, 12, 20),
        status=ReportStatus.FINAL,
        homeroom_notes="Tingkatkan prestasi",
        sick_days=0,
        permission_days=0,
        absent_days=0,
        behavior_score="A",
        diligence_score="B",
        neatness_score="A",
    )
    card.subjects = [
        ReportCardSubject(
            id=uuid4(),
            subject_name=f"Mata Pelajaran {index}",
            category="WAJIB",
            sort_order=index,
            kkm=70,
            final_score=80,
            description=description,
        )
        for index in range(1, 13)
    ]
    card.extracurriculars = [
        ReportCardExtracurricular(
            id=uuid4(),
            name="Tajwid",
            score="B",
            description="Aktif dalam kegiatan ekstrakurikuler ini",
            sort_order=1,
        )
    ]
    return card


def test_kkm_pdf_uses_explicit_paper_size_and_margins():
    branding = SchoolBranding(
        name="SMP Islam Bina Cendekia Aqwam",
        short_name="SMPI",
        foundation_name="Yayasan Bina Cendekia Aqwam",
        accreditation_status="A",
        accreditation_number="123",
        website="-",
        email="smp@example.com",
        phone="0852",
        report_place="Gitak Demung",
        address="Dusun Gitak Demung",
        city="Gangga",
        npsn="12345678",
        logo_url=None,
        logo_path=None,
    )
    card = _full_kkm_card(None)
    a4_pdf = create_report_card_pdf(
        [card], branding, paper=build_report_paper("A4", 210, 297, "NORMAL")
    )
    assert b"/Count 1" in a4_pdf
    assert b"/MediaBox [ 0 0 595" in a4_pdf
    assert_uses_cambria(a4_pdf)

    f4_pdf = create_report_card_pdf(
        [card], branding, paper=build_report_paper("F4", 210, 297, "NARROW")
    )
    assert b"/Count 1" in f4_pdf
    assert b"/MediaBox [ 0 0 609" in f4_pdf
    assert_uses_cambria(f4_pdf)

    custom_pdf = create_report_card_pdf(
        [card],
        branding,
        paper=build_report_paper("CUSTOM", 200, 280, "NARROW"),
    )
    assert b"/Count 1" in custom_pdf
    assert b"/MediaBox [ 0 0 566" in custom_pdf
    assert_uses_cambria(custom_pdf)

    # The helper default stays A4/Normal for callers that do not pass paper.
    default_pdf = create_report_card_pdf([card], branding)
    assert b"/MediaBox [ 0 0 595" in default_pdf


def test_kkm_predikat_column_fits_header():
    register_report_card_fonts()
    available = KKM_GRADE_WIDTHS[5] - 5 * mm
    assert stringWidth("PREDIKAT", CAMBRIA_FONT, KKM_BODY_FONT_SIZE) <= available


def test_kkm_nilai_huruf_column_is_wide_enough_for_one_line():
    register_report_card_fonts()
    available = KKM_GRADE_WIDTHS[4] - 5 * mm
    for score in range(0, 101):
        words = score_to_words(score)
        assert stringWidth(words, CAMBRIA_FONT, KKM_BODY_FONT_SIZE) <= available


def test_kkm_decimal_score_words_stay_inside_huruf_column():
    register_report_card_fonts()
    available = KKM_GRADE_WIDTHS[4] - 5 * mm
    card = _full_kkm_card(None)
    subject = card.subjects[0]
    styles = _kkm_styles()

    for score in (85.60, 70.50):
        subject.final_score = score
        cell = _kkm_subject_row("1", subject, styles)[4]
        assert isinstance(cell, Paragraph)
        width, height = cell.wrap(available, 1000)
        assert width <= available
        assert height <= KKM_BODY_LEADING * 1.1

    for score in (89.99, 99.99):
        subject.final_score = score
        cell = _kkm_subject_row("1", subject, styles)[4]
        assert isinstance(cell, Paragraph)
        width, height = cell.wrap(available, 1000)
        assert width <= available
        assert height > KKM_BODY_LEADING * 1.1


def test_kkm_notes_are_bold_and_prominent():
    styles = _kkm_styles()
    card = _full_kkm_card(None)
    card.homeroom_notes = "Tingkatkan <prestasi> & rajin"
    branding = SchoolBranding(
        name="SMP Islam Bina Cendekia Aqwam",
        short_name="SMPI",
        foundation_name=None,
        accreditation_status=None,
        accreditation_number=None,
        website=None,
        email=None,
        phone=None,
        report_place=None,
        address=None,
        city=None,
        npsn=None,
        logo_url=None,
        logo_path=Path(),
    )

    notes_box = _kkm_page_two(card, branding, None, styles)[0]
    label = notes_box._cellvalues[0][0]
    body = notes_box._cellvalues[1][0]
    assert isinstance(label, Paragraph)
    assert isinstance(body, Paragraph)
    assert label.style.fontName == CAMBRIA_BOLD_FONT
    assert body.style.fontName == CAMBRIA_BOLD_FONT
    assert label.style.fontSize > KKM_BODY_FONT_SIZE
    assert body.style.fontSize > label.style.fontSize
    assert body.getPlainText() == "Tingkatkan <prestasi> & rajin"


def test_kkm_subject_column_fits_long_names_on_one_line():
    register_report_card_fonts()
    available = KKM_GRADE_WIDTHS[1] - 5 * mm
    for name in (
        "Pendidikan Agama Islam dan Budi Pekerti",
        "Pend. Pancasila dan Kewarganegaraan",
        "Pendidikan Jasmani, Olahraga, dan Kesehatan",
    ):
        assert stringWidth(name, CAMBRIA_FONT, KKM_BODY_FONT_SIZE) <= available


def test_kkm_subject_names_render_as_one_paragraph_line():
    register_report_card_fonts()
    style = ParagraphStyle(
        "kkm_subject_test",
        fontName=CAMBRIA_FONT,
        fontSize=KKM_BODY_FONT_SIZE,
        leading=KKM_BODY_LEADING,
    )
    available = KKM_GRADE_WIDTHS[1] - 5 * mm
    for name in (
        "Pendidikan Agama Islam dan Budi Pekerti",
        "Pend. Pancasila dan Kewarganegaraan",
        "Pendidikan Jasmani, Olahraga, dan Kesehatan",
    ):
        _, height = Paragraph(name, style).wrap(available, 1000)
        assert height <= KKM_BODY_LEADING * 1.1


def test_kkm_grade_table_still_fits_a4_width():
    assert sum(KKM_GRADE_WIDTHS) == pytest.approx(180 * mm)


def test_kkm_pdf_header_includes_logo(tmp_path):
    logo_path = tmp_path / "logo.png"
    Image.new("RGB", (40, 40), (30, 111, 86)).save(logo_path)
    branding = SchoolBranding(
        name="SMP Islam Bina Cendekia Aqwam",
        short_name="SMPI",
        foundation_name="Yayasan Bina Cendekia Aqwam",
        accreditation_status="A",
        accreditation_number="123",
        website="-",
        email="smp@example.com",
        phone="0852",
        report_place="Gitak Demung",
        address="Dusun Gitak Demung",
        city="Gangga",
        npsn="12345678",
        logo_url=None,
        logo_path=logo_path,
    )
    pdf = create_report_card_pdf([_full_kkm_card(None)], branding)
    assert b"/Subtype /Image" in pdf
    assert b"/Count 1" in pdf
    assert_uses_cambria(pdf)


def test_k13_report_signature_displays_parent_name():
    card = _full_kkm_card("Deskripsi")
    card.grading_mode = GradingMode.K13
    card.parent_name = "Wali Murid K13"
    branding = SchoolBranding(
        name="SMP Uji",
        short_name="SMPU",
        foundation_name=None,
        accreditation_status="A",
        accreditation_number="1",
        website=None,
        email=None,
        phone=None,
        report_place=None,
        address="Jalan Uji",
        city="Kota Uji",
        npsn=None,
        logo_url=None,
        logo_path=Path("/tidak-ada-logo.png"),
    )
    flowables = _card_flowables(card, branding, {})
    signature = flowables[-1]
    assert isinstance(signature, Table)
    signature_text = " ".join(
        cell.text for cell in signature._cellvalues[0] if isinstance(cell, Paragraph)
    )
    assert "Wali Murid K13" in signature_text


def test_kkm_report_signature_displays_parent_name():
    card = _full_kkm_card("Deskripsi")
    card.parent_name = "Wali Murid KKM"
    branding = SchoolBranding(
        name="SMP Uji",
        short_name="SMPU",
        foundation_name=None,
        accreditation_status="A",
        accreditation_number="1",
        website=None,
        email=None,
        phone=None,
        report_place=None,
        address="Jalan Uji",
        city="Kota Uji",
        npsn=None,
        logo_url=None,
        logo_path=Path("/tidak-ada-logo.png"),
    )
    flowables = _kkm_page_two(card, branding, "Kepala Sekolah", _kkm_styles())
    signature = flowables[-1]
    assert isinstance(signature, Table)
    signature_text = " ".join(
        cell.text for cell in signature._cellvalues[0] if isinstance(cell, Paragraph)
    )
    assert "Wali Murid KKM" in signature_text


def test_kkm_report_signature_aligns_parent_name_with_school_signers():
    card = _full_kkm_card("Deskripsi")
    card.parent_name = "Wali Murid KKM"
    branding = SchoolBranding(
        name="SMP Uji",
        short_name="SMPU",
        foundation_name=None,
        accreditation_status="A",
        accreditation_number="1",
        website=None,
        email=None,
        phone=None,
        report_place=None,
        address="Jalan Uji",
        city="Kota Uji",
        npsn=None,
        logo_url=None,
        logo_path=Path("/tidak-ada-logo.png"),
    )
    signature = _kkm_page_two(card, branding, "Kepala Sekolah", _kkm_styles())[-1]
    assert isinstance(signature, Table)
    # The parent block is one line shorter than the two NIP blocks, so the
    # old bottom alignment pushed "Orang Tua/Wali" name below the others.
    heights = [cell.wrap(60 * mm, 1000)[1] for cell in signature._cellvalues[0]]
    assert len(set(heights)) > 1
    signature.wrap(180 * mm, 1000)
    assert [cell_style.valign for cell_style in signature._cellStyles[0]] == [
        "TOP",
        "TOP",
        "TOP",
    ]


def test_kkm_pdf_has_no_footer():
    card = _full_kkm_card("Deskripsi")
    branding = SchoolBranding(
        name="SMP Uji",
        short_name="SMPU",
        foundation_name=None,
        accreditation_status="A",
        accreditation_number="1",
        website=None,
        email=None,
        phone=None,
        report_place=None,
        address="Jalan Uji",
        city="Kota Uji",
        npsn=None,
        logo_url=None,
        logo_path=Path("/tidak-ada-logo.png"),
    )
    flowables = _kkm_card_flowables(card, branding, {}, {})

    def paragraph_texts(item):
        if isinstance(item, Paragraph):
            return [item.text]
        if isinstance(item, Table):
            return [
                text
                for row in item._cellvalues
                for cell in row
                for text in paragraph_texts(cell)
            ]
        return []

    texts = [text for flowable in flowables for text in paragraph_texts(flowable)]
    assert all("Page 1 of 1" not in text for text in texts)
    assert all("Laporan Hasil Belajar Semester" not in text for text in texts)
