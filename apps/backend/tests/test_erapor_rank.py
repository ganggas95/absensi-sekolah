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
from app.services.report_cards import class_rank_map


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


def test_admin_can_override_class_rank_with_digits_dash_or_empty():
    client, db = _client()
    admin = User(
        username=f"admin-rank-{uuid4().hex[:6]}",
        hashed_password="unused",
        full_name="Admin Rank",
        role=Role.ADMIN,
    )
    teacher = User(
        username=f"guru-rank-{uuid4().hex[:6]}",
        hashed_password="unused",
        full_name="Guru Rank",
        role=Role.GURU,
    )
    year = AcademicYear(year_name=f"TA-{uuid4().hex[:6]}", is_active=True)
    rombel = Rombel(name="VII Rank", academic_year=year)
    subject = Subject(code=f"RANK-{uuid4().hex[:5]}", name="Mapel Rank")
    first = Student(nisn=f"1{uuid4().int % 10**9:09d}", full_name="Siswa Rank Satu", rombel=rombel)
    second = Student(nisn=f"2{uuid4().int % 10**9:09d}", full_name="Siswa Rank Dua", rombel=rombel)
    db.add_all([admin, teacher, year, subject, first, second])
    db.commit()
    first_card = _card(db, year, rombel, first, subject, 90)
    second_card = _card(db, year, rombel, second, subject, 80)
    db.commit()

    try:
        app.dependency_overrides[current_user] = lambda: admin
        params = {"academic_year_id": str(year.id), "semester": "GANJIL"}
        initial = client.get(f"/api/v1/erapor/cards/{first.id}", params=params)
        assert initial.status_code == 200
        assert initial.json()["class_rank"] == 1
        assert initial.json()["class_rank_override"] is None

        ranked = client.put(
            f"/api/v1/erapor/cards/{first.id}/rank",
            params=params,
            json={"class_rank": "2"},
        )
        assert ranked.status_code == 200, ranked.text
        assert ranked.json()["class_rank"] == 2
        assert ranked.json()["class_rank_override"] == "2"
        # Peringkat siswa lain tidak ikut dikoreksi.
        assert class_rank_map(db, year.id, Semester.GANJIL, rombel.id)[second_card.id][0] == 2

        dashed = client.put(
            f"/api/v1/erapor/cards/{first.id}/rank",
            params=params,
            json={"class_rank": "-"},
        )
        assert dashed.status_code == 200
        assert dashed.json()["class_rank"] is None
        assert dashed.json()["class_rank_override"] == "-"

        cleared = client.put(
            f"/api/v1/erapor/cards/{first.id}/rank",
            params=params,
            json={"class_rank": ""},
        )
        assert cleared.status_code == 200
        assert cleared.json()["class_rank"] == 1
        assert cleared.json()["class_rank_override"] is None

        # Nilai manual tetap dapat diubah admin meskipun rapor sudah final.
        first_card.status = ReportStatus.FINAL
        db.commit()
        final_ranked = client.put(
            f"/api/v1/erapor/cards/{first.id}/rank",
            params=params,
            json={"class_rank": "1"},
        )
        assert final_ranked.status_code == 200
        assert final_ranked.json()["class_rank"] == 1
        assert final_ranked.json()["class_rank_override"] == "1"

        for invalid in ("A", "-5", "2.5", "--", "1 2"):
            response = client.put(
                f"/api/v1/erapor/cards/{first.id}/rank",
                params=params,
                json={"class_rank": invalid},
            )
            assert response.status_code == 422, invalid

        app.dependency_overrides[current_user] = lambda: teacher
        forbidden = client.put(
            f"/api/v1/erapor/cards/{first.id}/rank",
            params=params,
            json={"class_rank": "1"},
        )
        assert forbidden.status_code == 403
    finally:
        app.dependency_overrides.clear()
        db.close()
