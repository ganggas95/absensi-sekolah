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
    ReportCardSubject,
    Role,
    Rombel,
    Student,
    Subject,
    User,
)
from app.services.subject_order import (
    DEFAULT_SUBJECT_SORT_ORDER,
    ERAPOR_SUBJECT_ORDER,
    match_erapor_subject_order,
    normalize_subject_name,
)


@pytest.mark.parametrize(
    ("name", "position"),
    [
        ("Pendidikan Agama Islam dan Budi Pekerti", 1),
        ("Pendidikan Agama Islam", 1),
        ("PAI", 1),
        ("Pend. Pancasila dan Kewarganegaraan", 2),
        ("PPKn", 2),
        ("Bahasa Indonesia", 3),
        ("B. Indonesia", 3),
        ("Matematika", 4),
        ("MTK", 4),
        ("Ilmu Pengetahuan Alam", 5),
        ("IPA", 5),
        ("Ilmu Pengetahuan Sosial", 6),
        ("IPS", 6),
        ("Bahasa Inggris", 7),
        ("Pendidikan Jasmani dan Kesehatan", 8),
        ("PJOK", 8),
        ("Bahasa Arab", 9),
        ("Informatika / Design Grafis", 10),
        ("TIK", 10),
        ("Prakarya", 11),
        ("Ke-NWDI-an", 12),
        ("Ta’limul Muta’allim", 13),
        ("Mapel Tambahan", None),
    ],
)
def test_match_erapor_subject_order(name, position):
    assert match_erapor_subject_order(name) == position


def test_normalize_subject_name_handles_punctuation_and_apostrophes():
    assert (
        normalize_subject_name("  Pend.  Pancasila / Kewarganegaraan ")
        == "pend pancasila kewarganegaraan"
    )
    assert normalize_subject_name("Ta’limul Muta’allim") == "talimul mutaallim"
    assert normalize_subject_name("Ke-NWDI-an") == "ke nwdi an"


def test_canonical_positions_are_contiguous():
    assert [position for position, _ in ERAPOR_SUBJECT_ORDER] == list(range(1, 14))


def _app_client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session = Session()
    admin = User(
        id=uuid4(),
        username="subject-order-admin",
        hashed_password="unused",
        full_name="Admin Urutan",
        role=Role.ADMIN,
    )
    year = AcademicYear(year_name=f"TA-{uuid4().hex[:6]}", is_active=True)
    rombel = Rombel(name="VII A", academic_year=year)
    student = Student(
        nisn=f"94{uuid4().int % 10**8:08d}",
        full_name="Siswa Urutan",
        gender="L",
        rombel=rombel,
    )
    session.add_all([admin, year, student])
    session.commit()

    def override_get_db():
        yield session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[current_user] = lambda: admin
    return TestClient(app), session, engine, year, rombel, student


def _cleanup(client, session, engine):
    client.close()
    app.dependency_overrides.clear()
    session.close()
    Base.metadata.drop_all(engine)
    engine.dispose()


def test_management_and_erapor_subject_lists_follow_sort_order():
    client, session, engine, year, rombel, _ = _app_client()
    try:
        session.add_all(
            [
                Subject(code="ORD-C", name="Mapel C", sort_order=3),
                Subject(code="ORD-A", name="Mapel A", sort_order=1),
                Subject(code="ORD-B", name="Mapel B", sort_order=2),
            ]
        )
        session.commit()

        management = client.get("/api/v1/management/subjects")
        assert management.status_code == 200
        assert [row["name"] for row in management.json()] == [
            "Mapel A",
            "Mapel B",
            "Mapel C",
        ]

        erapor = client.get(
            "/api/v1/erapor/subjects",
            params={
                "academic_year_id": str(year.id),
                "rombel_id": str(rombel.id),
            },
        )
        assert erapor.status_code == 200
        assert [row["name"] for row in erapor.json()] == [
            "Mapel A",
            "Mapel B",
            "Mapel C",
        ]
    finally:
        _cleanup(client, session, engine)


def test_new_subject_defaults_to_end_of_order_but_zero_is_preserved():
    client, session, engine, year, rombel, _ = _app_client()
    try:
        defaulted = client.post(
            "/api/v1/management/subjects",
            json={"code": "NEW-1", "name": "Mapel Baru"},
        )
        assert defaulted.status_code == 201
        assert defaulted.json()["sort_order"] == DEFAULT_SUBJECT_SORT_ORDER

        first = client.post(
            "/api/v1/management/subjects",
            json={"code": "NEW-0", "name": "Mapel Pertama", "sort_order": 0},
        )
        assert first.status_code == 201
        assert first.json()["sort_order"] == 0
    finally:
        _cleanup(client, session, engine)


def test_report_card_subjects_follow_master_order_and_refresh_on_finalize():
    client, session, engine, year, rombel, student = _app_client()
    try:
        subject_a = Subject(code="ORD-A", name="Mapel A", sort_order=1)
        subject_b = Subject(code="ORD-B", name="Mapel B", sort_order=2)
        subject_c = Subject(code="ORD-C", name="Mapel C", sort_order=3)
        session.add_all([subject_a, subject_b, subject_c])
        session.commit()
        subject_a_id = subject_a.id
        subject_b_id = subject_b.id
        subject_c_id = subject_c.id

        created = client.put(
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
                        "subject_id": str(subject_c_id),
                        "knowledge_score": 80,
                        "skills_score": 80,
                    },
                    {
                        "subject_id": str(subject_a_id),
                        "knowledge_score": 80,
                        "skills_score": 80,
                    },
                    {
                        "subject_id": str(subject_b_id),
                        "knowledge_score": 80,
                        "skills_score": 80,
                    },
                ],
            },
        )
        assert created.status_code == 200
        created_data = created.json()
        assert [row["subject_name"] for row in created_data["subjects"]] == [
            "Mapel A",
            "Mapel B",
            "Mapel C",
        ]
        assert [row["sort_order"] for row in created_data["subjects"]] == [1, 2, 3]

        snapshot_orders = {
            row.subject_id: row.sort_order
            for row in session.query(ReportCardSubject).all()
        }
        assert snapshot_orders == {
            subject_a_id: 1,
            subject_b_id: 2,
            subject_c_id: 3,
        }

        subject_a.sort_order = 30
        subject_b.sort_order = 20
        subject_c.sort_order = 10
        session.commit()

        finalized = client.post(
            f"/api/v1/erapor/cards/{student.id}/finalize",
            params={
                "academic_year_id": str(year.id),
                "semester": "GANJIL",
            },
        )
        assert finalized.status_code == 200
        assert [row["subject_name"] for row in finalized.json()["subjects"]] == [
            "Mapel C",
            "Mapel B",
            "Mapel A",
        ]
    finally:
        _cleanup(client, session, engine)
