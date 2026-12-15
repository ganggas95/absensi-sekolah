from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.deps import current_user
from app.main import app
from app.models import Role, User


def test_kkm_master_data_fields_and_nis_uniqueness():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine, autoflush=False, autocommit=False)()
    admin = User(
        id=uuid4(),
        username="kkm-master-admin",
        hashed_password="unused",
        full_name="Admin KKM Master",
        role=Role.ADMIN,
    )
    session.add(admin)
    session.commit()

    def override_get_db():
        yield session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[current_user] = lambda: admin
    client = TestClient(app)
    try:
        subject = client.post(
            "/api/v1/management/subjects",
            json={
                "code": "KKM-MULOK",
                "name": "Ke-NWDI-an",
                "category": "MULOK",
                "sort_order": 12,
                "default_kkm": 70,
                "default_interval_length": 13.3,
            },
        )
        assert subject.status_code == 201
        assert subject.json()["category"] == "MULOK"
        assert subject.json()["sort_order"] == 12
        assert subject.json()["default_kkm"] == 70
        assert subject.json()["default_interval_length"] == 13.3

        updated = client.put(
            f"/api/v1/management/subjects/{subject.json()['id']}",
            json={"default_interval_length": 10.25},
        )
        assert updated.status_code == 200
        assert updated.json()["default_interval_length"] == 10.25
        for invalid_interval in (0, 100.01, 13.333):
            rejected = client.put(
                f"/api/v1/management/subjects/{subject.json()['id']}",
                json={"default_interval_length": invalid_interval},
            )
            assert rejected.status_code == 422

        rombel = client.post(
            "/api/v1/management/rombels",
            json={"name": "VII A", "class_level": "VII (Tujuh)"},
        )
        assert rombel.status_code == 201
        assert rombel.json()["class_level"] == "VII (Tujuh)"

        student = client.post(
            "/api/v1/management/students",
            json={
                "nis": "0013",
                "nisn": "3132406734",
                "full_name": "Dwiq Santika",
                "gender": "L",
                "parent_name": "Orang Tua Dwiq",
                "rombel_id": rombel.json()["id"],
            },
        )
        assert student.status_code == 201
        assert student.json()["nis"] == "0013"
        assert student.json()["parent_name"] == "Orang Tua Dwiq"

        duplicate = client.post(
            "/api/v1/management/students",
            json={
                "nis": "0013",
                "full_name": "Siswa Duplikat",
            },
        )
        assert duplicate.status_code == 409
    finally:
        client.close()
        app.dependency_overrides.clear()
        session.close()
        Base.metadata.drop_all(engine)
        engine.dispose()
