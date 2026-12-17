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


def _client():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine, autoflush=False, autocommit=False)()
    client = TestClient(app)

    def override_get_db():
        yield session

    app.dependency_overrides[get_db] = override_get_db
    return client, session


def _card(session, year, rombel, student, subject, score):
    now = datetime.now(timezone.utc)
    card = ReportCard(
        academic_year_id=year.id,
        semester=Semester.GANJIL,
        student_id=student.id,
        rombel_id=rombel.id,
        student_name=student.full_name,
        nisn=student.nisn,
        rombel_name=rombel.name,
        grading_mode=GradingMode.KKM,
        created_at=now,
        updated_at=now,
    )
    card.subjects.append(
        ReportCardSubject(
            subject_id=subject.id,
            subject_name=subject.name,
            final_score=score,
            kkm=70,
        )
    )
    session.add(card)
    return card


def test_bulk_finalize_rombel_reports_blockers_and_keeps_going():
    client, db = _client()
    admin = User(
        username=f"admin-bulk-{uuid4().hex[:6]}",
        hashed_password="unused",
        full_name="Admin Bulk",
        role=Role.ADMIN,
    )
    teacher = User(
        username=f"guru-bulk-{uuid4().hex[:6]}",
        hashed_password="unused",
        full_name="Guru Bulk",
        role=Role.GURU,
    )
    year = AcademicYear(year_name=f"TA-{uuid4().hex[:6]}", is_active=True)
    rombel = Rombel(name="VII Bulk", academic_year=year)
    subject = Subject(code=f"BULK-{uuid4().hex[:5]}", name="Mapel Bulk")
    already_final = Student(
        nisn=f"1{uuid4().int % 10**9:09d}",
        full_name="01 Sudah Final",
        rombel=rombel,
    )
    incomplete = Student(
        nisn=f"2{uuid4().int % 10**9:09d}",
        full_name="02 Nilai Belum Lengkap",
        rombel=rombel,
    )
    ready = Student(
        nisn=f"3{uuid4().int % 10**9:09d}",
        full_name="03 Siap Difinalisasi",
        rombel=rombel,
    )
    missing_card = Student(
        nisn=f"4{uuid4().int % 10**9:09d}",
        full_name="04 Belum Ada Rapor",
        rombel=rombel,
    )
    inactive = Student(
        nisn=f"5{uuid4().int % 10**9:09d}",
        full_name="05 Siswa Nonaktif",
        rombel=rombel,
        is_active=False,
    )
    db.add_all(
        [
            admin,
            teacher,
            year,
            subject,
            already_final,
            incomplete,
            ready,
            missing_card,
            inactive,
        ]
    )
    db.commit()

    finalized_card = _card(db, year, rombel, already_final, subject, 90)
    finalized_card.status = ReportStatus.FINAL
    incomplete_card = _card(db, year, rombel, incomplete, subject, None)
    ready_card = _card(db, year, rombel, ready, subject, 80)
    inactive_card = _card(db, year, rombel, inactive, subject, 80)
    db.commit()

    try:
        app.dependency_overrides[current_user] = lambda: admin
        response = client.post(
            "/api/v1/erapor/cards/finalize-bulk",
            json={
                "academic_year_id": str(year.id),
                "semester": "GANJIL",
                "rombel_id": str(rombel.id),
            },
        )
        assert response.status_code == 200, response.text
        result = response.json()
        assert result["finalized_count"] == 1
        assert result["already_final_count"] == 1
        assert len(result["failures"]) == 2
        reasons = {
            failure["student_name"]: failure["reason"] for failure in result["failures"]
        }
        assert "Nilai akhir belum lengkap" in reasons["02 Nilai Belum Lengkap"]
        assert reasons["04 Belum Ada Rapor"] == "Rapor belum dibuat"
        assert "1 rapor difinalisasi" in result["message"]
        assert "1 rapor sudah final" in result["message"]
        assert "2 rapor belum dapat difinalisasi" in result["message"]

        db.expire_all()
        assert db.get(ReportCard, ready_card.id).status == ReportStatus.FINAL
        assert db.get(ReportCard, incomplete_card.id).status == ReportStatus.DRAFT
        assert db.get(ReportCard, finalized_card.id).status == ReportStatus.FINAL
        # Cards for inactive students are not part of the rombel finalization.
        assert db.get(ReportCard, inactive_card.id).status == ReportStatus.DRAFT

        second = client.post(
            "/api/v1/erapor/cards/finalize-bulk",
            json={
                "academic_year_id": str(year.id),
                "semester": "GANJIL",
                "rombel_id": str(rombel.id),
            },
        )
        assert second.status_code == 200
        assert second.json()["finalized_count"] == 0
        assert second.json()["already_final_count"] == 2
        assert len(second.json()["failures"]) == 2

        app.dependency_overrides[current_user] = lambda: teacher
        forbidden = client.post(
            "/api/v1/erapor/cards/finalize-bulk",
            json={
                "academic_year_id": str(year.id),
                "semester": "GANJIL",
                "rombel_id": str(rombel.id),
            },
        )
        assert forbidden.status_code == 403
    finally:
        app.dependency_overrides.clear()
        db.close()
