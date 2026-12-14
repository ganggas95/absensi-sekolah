from datetime import datetime, timezone
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.deps import current_user
from app.main import app
from app.models import (
    AcademicYear,
    ERaporSettings,
    ERaporSettingsAudit,
    GradingMode,
    ReportCard,
    ReportCardSubject,
    ReportStatus,
    Role,
    Rombel,
    Student,
    Subject,
    User,
)
from app.services.erapor_settings import (
    apply_settings,
    clone_settings_for_year,
    count_draft_cards,
    grading_mode_for_year,
    paper_for_year,
    resolve_settings,
)


def build_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine, autoflush=False, autocommit=False)()
    return session, engine


def build_fixture(session):
    admin = User(
        id=uuid4(),
        username=f"settings-admin-{uuid4().hex[:6]}",
        hashed_password="unused",
        full_name="Admin Pengaturan",
        role=Role.ADMIN,
    )
    year = AcademicYear(year_name="2026/2027", is_active=True)
    other_year = AcademicYear(year_name="2027/2028", is_active=False)
    subject = Subject(code="SET-MTK", name="Matematika", default_kkm=75)
    rombel = Rombel(name="Kelas 8A", academic_year=year)
    student = Student(full_name="Siswa Draft", gender="L", rombel=rombel)
    final_student = Student(full_name="Siswa Final", gender="P", rombel=rombel)
    session.add_all(
        [admin, year, other_year, subject, rombel, student, final_student]
    )
    session.flush()

    draft = ReportCard(
        academic_year_id=year.id,
        semester="GANJIL",
        student_id=student.id,
        rombel_id=rombel.id,
        student_name=student.full_name,
        rombel_name=rombel.name,
        grading_mode=GradingMode.K13,
        status=ReportStatus.DRAFT,
    )
    final = ReportCard(
        academic_year_id=year.id,
        semester="GANJIL",
        student_id=final_student.id,
        rombel_id=rombel.id,
        student_name=final_student.full_name,
        rombel_name=rombel.name,
        grading_mode=GradingMode.K13,
        status=ReportStatus.FINAL,
    )
    session.add_all([draft, final])
    session.flush()
    session.add_all(
        [
            ReportCardSubject(
                report_card=draft,
                subject_id=subject.id,
                subject_name=subject.name,
                kkm=75,
                knowledge_score=90,
                skills_score=80,
                final_score=85,
                predicate="A",
            ),
            ReportCardSubject(
                report_card=final,
                subject_id=subject.id,
                subject_name=subject.name,
                kkm=75,
                knowledge_score=90,
                skills_score=80,
                final_score=85,
                predicate="A",
            ),
        ]
    )
    session.commit()
    return admin, year, other_year, draft, final


def test_settings_apply_updates_only_draft_cards_per_year():
    session, engine = build_session()
    try:
        admin, year, other_year, draft, final = build_fixture(session)

        assert count_draft_cards(session, year.id) == 1
        assert grading_mode_for_year(session, year.id) == GradingMode.K13
        resolved = resolve_settings(session, other_year.id)
        assert resolved.is_configured is False

        row, affected, changed = apply_settings(
            session,
            year,
            admin,
            grading_mode=GradingMode.KKM,
            paper_size="F4",
            paper_width_mm=215,
            paper_height_mm=330,
            paper_margin="NARROW",
        )
        session.commit()

        assert affected == 1
        assert changed == 1
        assert row.grading_mode == GradingMode.KKM
        assert row.report_paper_size == "F4"
        assert row.report_margin == "NARROW"

        session.refresh(draft)
        session.refresh(final)
        assert draft.grading_mode == GradingMode.KKM
        assert final.grading_mode == GradingMode.K13
        # KKM 75, final 85 -> A (A requires >= KKM + 10).
        assert draft.subjects[0].predicate == "A"

        paper = paper_for_year(session, year.id)
        assert paper.page_width_mm == 215
        assert paper.page_height_mm == 330

        # A second year keeps its own defaults.
        other = resolve_settings(session, other_year.id)
        assert other.grading_mode == GradingMode.K13
        assert other.paper.page_width_mm == 210
        assert session.query(ERaporSettings).count() == 1

        clone_settings_for_year(session, year, other_year, admin)
        session.commit()
        cloned = resolve_settings(session, other_year.id)
        assert cloned.grading_mode == GradingMode.KKM
        assert cloned.paper.page_width_mm == 215
        assert session.query(ERaporSettings).count() == 2

        audit = session.query(ERaporSettingsAudit).one()
        assert audit.action == "UPDATE"
        assert audit.affected_draft_cards == 1
        assert audit.old_values["grading_mode"] == "K13"
        assert audit.new_values["grading_mode"] == "KKM"
    finally:
        session.close()
        engine.dispose()


def test_settings_endpoint_updates_and_counts_drafts():
    session, engine = build_session()
    try:
        admin, year, _, draft, _ = build_fixture(session)

        def override_get_db():
            yield session

        app.dependency_overrides[get_db] = override_get_db
        app.dependency_overrides[current_user] = lambda: admin
        client = TestClient(app)

        initial = client.get(
            "/api/v1/erapor/settings",
            params={"academic_year_id": str(year.id)},
        )
        assert initial.status_code == 200
        assert initial.json()["draft_card_count"] == 1
        assert initial.json()["grading_mode"] == "K13"

        preview = client.post(
            "/api/v1/erapor/settings/preview",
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
        assert preview.status_code == 200
        assert preview.json()["draft_card_count"] == 1
        assert preview.json()["draft_cards_missing_kkm"] == 0

        updated = client.put(
            "/api/v1/erapor/settings",
            params={"academic_year_id": str(year.id)},
            json={
                "grading_mode": "MERDEKA",
                "paper": {
                    "size": "CUSTOM",
                    "margin": "MODERATE",
                    "custom_width_mm": 220,
                    "custom_height_mm": 320,
                },
            },
        )
        assert updated.status_code == 200
        payload = updated.json()
        assert payload["grading_mode"] == "MERDEKA"
        assert payload["paper"]["size"] == "CUSTOM"
        assert payload["paper"]["content_width_mm"] == 195
        assert payload["draft_card_count"] == 1
        assert payload["is_configured"] is True

        session.refresh(draft)
        assert draft.grading_mode == GradingMode.MERDEKA
        assert draft.subjects[0].final_score == 85

        history = client.get(
            "/api/v1/erapor/settings/history",
            params={"academic_year_id": str(year.id)},
        )
        assert history.status_code == 200
        assert len(history.json()) == 1
        assert history.json()[0]["actor_name"] == "Admin Pengaturan"
    finally:
        app.dependency_overrides.clear()
        session.close()
        engine.dispose()
