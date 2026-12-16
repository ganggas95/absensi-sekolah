from datetime import date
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
    Extracurricular,
    Role,
    Rombel,
    SchoolHeadmaster,
    SchoolProfile,
    Student,
    Subject,
    User,
)
from app.services.attendance_records import local_today


def test_extracurricular_master_and_report_binding():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine, autoflush=False, autocommit=False)()
    admin = User(
        id=uuid4(),
        username="ekskul-admin",
        hashed_password="unused",
        full_name="Admin Ekskul",
        role=Role.ADMIN,
    )
    year = AcademicYear(year_name="2026/2027", is_active=True)
    next_year = AcademicYear(year_name="2027/2028", is_active=False)
    subject = Subject(code="EKS-MTK", name="Matematika Ekskul")
    session.add_all([admin, year, next_year, subject])
    session.flush()
    rombel = Rombel(name="VII A", academic_year_id=year.id)
    session.add(rombel)
    session.flush()
    student = Student(
        nis="0013",
        full_name="Dwiq Santika",
        parent_name="Orang Tua Dwiq",
        gender="L",
        rombel_id=rombel.id,
    )
    other_student = Student(
        nis="0014",
        full_name="Siswa Ekskul Lain",
        gender="P",
        rombel_id=rombel.id,
    )
    session.add_all([student, other_student])
    session.add(
        SchoolProfile(
            id=1,
            name="SMP Ekskul",
            report_place="Gitak Demung",
            address="Dusun Gitak Demung",
            city="Gangga",
        )
    )
    session.add(
        SchoolHeadmaster(
            name="Kepala Ekskul",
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
        created = client.post(
            "/api/v1/management/extracurriculars",
            json={
                "academic_year_id": str(year.id),
                "name": "Tajwid",
                "sort_order": 1,
            },
        )
        assert created.status_code == 201
        master = created.json()
        assert master["name"] == "Tajwid"
        assert master["is_active"] is True
        joined = client.post(
            f"/api/v1/extracurriculars/{master['id']}/participants",
            json={"student_ids": [str(student.id)]},
        )
        assert joined.status_code == 201

        duplicate = client.post(
            "/api/v1/management/extracurriculars",
            json={
                "academic_year_id": str(year.id),
                "name": "Tajwid",
            },
        )
        assert duplicate.status_code == 409

        other_year = client.post(
            "/api/v1/management/extracurriculars",
            json={
                "academic_year_id": str(next_year.id),
                "name": "Tajwid",
                "sort_order": 1,
            },
        )
        assert other_year.status_code == 201

        listed = client.get(
            "/api/v1/management/extracurriculars",
            params={"academic_year_id": str(year.id)},
        )
        assert listed.status_code == 200
        assert [item["name"] for item in listed.json()] == ["Tajwid"]

        updated = client.put(
            f"/api/v1/management/extracurriculars/{master['id']}",
            json={"name": "Tajwid Lanjut", "sort_order": 2},
        )
        assert updated.status_code == 200
        assert updated.json()["name"] == "Tajwid Lanjut"

        wrong_year = client.put(
            f"/api/v1/erapor/cards/{other_student.id}",
            params={
                "academic_year_id": str(year.id),
                "semester": "GANJIL",
            },
            json={
                "rombel_id": str(rombel.id),
                "grading_mode": "K13",
                "extracurriculars": [
                    {
                        "extracurricular_id": other_year.json()["id"],
                        "score": "B",
                    }
                ],
                "subjects": [
                    {
                        "subject_id": str(subject.id),
                        "final_score": 80,
                    }
                ],
            },
        )
        assert wrong_year.status_code == 422

        created_card = client.put(
            f"/api/v1/erapor/cards/{student.id}",
            params={
                "academic_year_id": str(year.id),
                "semester": "GANJIL",
            },
            json={
                "rombel_id": str(rombel.id),
                "grading_mode": "K13",
                "subjects": [
                    {
                        "subject_id": str(subject.id),
                        "final_score": 80,
                    }
                ],
            },
        )
        assert created_card.status_code == 200
        card_data = created_card.json()
        assert card_data["report_date"] is None
        assert card_data["parent_name"] == "Orang Tua Dwiq"
        assert card_data["report_place"] == "Gitak Demung"

        finalized = client.post(
            f"/api/v1/erapor/cards/{student.id}/finalize",
            params={
                "academic_year_id": str(year.id),
                "semester": "GANJIL",
            },
        )
        assert finalized.status_code == 200
        final_data = finalized.json()
        assert final_data["report_date"] == local_today().isoformat()
        assert final_data["parent_name"] == "Orang Tua Dwiq"
        assert final_data["report_place"] == "Gitak Demung"
        assert [row["name"] for row in final_data["extracurriculars"]] == [
            "Tajwid Lanjut"
        ]

        moved = client.put(
            f"/api/v1/management/extracurriculars/{master['id']}",
            json={"academic_year_id": str(next_year.id)},
        )
        assert moved.status_code == 409

        rejected_override = client.put(
            f"/api/v1/erapor/cards/{other_student.id}",
            params={
                "academic_year_id": str(year.id),
                "semester": "GANJIL",
            },
            json={
                "rombel_id": str(rombel.id),
                "report_date": "2026-12-20",
                "parent_name": "Orang Tua Palsu",
                "report_place": "Tempat Palsu",
            },
        )
        assert rejected_override.status_code == 422
    finally:
        client.close()
        app.dependency_overrides.clear()
        session.close()
        Base.metadata.drop_all(engine)
        engine.dispose()
