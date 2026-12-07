from datetime import date, timedelta
from io import BytesIO
from uuid import uuid4

from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.deps import current_user
from app.main import app
from app.models import Role, User
from app.services import logo_storage


def _png(color: str = "red", size: int = 128) -> bytes:
    output = BytesIO()
    Image.new("RGB", (size, size), color).save(output, format="PNG")
    return output.getvalue()


def test_school_profile_logo_and_headmaster_history(tmp_path, monkeypatch):
    monkeypatch.setattr(logo_storage, "LOGO_STORAGE_DIR", tmp_path)
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine, autoflush=False, autocommit=False)()
    admin = User(
        id=uuid4(),
        username="school-admin",
        hashed_password="unused",
        full_name="Admin Sekolah",
        role=Role.ADMIN,
    )
    guru = User(
        id=uuid4(),
        username="school-guru",
        hashed_password="unused",
        full_name="Guru Sekolah",
        role=Role.GURU,
    )
    session.add_all([admin, guru])
    session.commit()

    def override_get_db():
        yield session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[current_user] = lambda: admin
    client = TestClient(app)
    try:
        profile = client.get("/api/v1/school-profile")
        assert profile.status_code == 200
        assert profile.json()["name"] == "SMPI Bina Cendekia Aqwam"

        updated = client.put(
            "/api/v1/school-profile",
            json={
                "name": "SMPI Contoh",
                "short_name": "SMPI",
                "foundation_name": "Yayasan Contoh",
                "accreditation_status": "A",
                "accreditation_number": "123",
                "website": "https://contoh.sch.id",
                "email": "smpi@example.com",
                "phone": "0852",
                "report_place": "Gitak Demung",
                "address": "Jl. Pendidikan 1",
                "city": "Makassar",
                "npsn": "12345678",
                "vision": "Visi sekolah",
                "mission": "Misi sekolah\nBaris dua",
            },
        )
        assert updated.status_code == 200
        assert updated.json()["city"] == "Makassar"
        assert updated.json()["npsn"] == "12345678"
        assert updated.json()["foundation_name"] == "Yayasan Contoh"
        assert updated.json()["accreditation_status"] == "A"
        assert updated.json()["report_place"] == "Gitak Demung"

        invalid_npsn = client.put(
            "/api/v1/school-profile",
            json={
                "name": "SMPI Contoh",
                "npsn": "123",
            },
        )
        assert invalid_npsn.status_code == 422

        first = client.post(
            "/api/v1/school-profile/headmasters",
            json={
                "name": "Kepala Lama",
                "nip": "111",
                "start_date": "2020-07-01",
            },
        )
        assert first.status_code == 201
        assert first.json()["end_date"] is None

        second = client.post(
            "/api/v1/school-profile/headmasters",
            json={
                "name": "Kepala Baru",
                "start_date": "2023-07-01",
                "close_current": True,
            },
        )
        assert second.status_code == 201
        history = client.get("/api/v1/school-profile/headmasters").json()
        old = next(item for item in history if item["name"] == "Kepala Lama")
        assert old["end_date"] == (date(2023, 7, 1) - timedelta(days=1)).isoformat()
        assert (
            next(item for item in history if item["end_date"] is None)["name"]
            == "Kepala Baru"
        )

        overlap = client.post(
            "/api/v1/school-profile/headmasters",
            json={
                "name": "Kepala Bentrok",
                "start_date": "2022-01-01",
                "end_date": "2022-12-31",
            },
        )
        assert overlap.status_code == 409

        public = client.get("/api/v1/school-profile/public")
        assert public.status_code == 200
        assert public.json()["name"] == "SMPI Contoh"
        assert public.json()["current_headmaster"]["name"] == "Kepala Baru"

        uploaded = client.post(
            "/api/v1/school-profile/logo",
            files={"logo": ("logo.png", _png(), "image/png")},
        )
        assert uploaded.status_code == 200
        logo_url = uploaded.json()["logo_url"]
        assert logo_url
        served = client.get(logo_url)
        assert served.status_code == 200
        assert served.headers["content-type"] == "image/png"

        replacement = client.post(
            "/api/v1/school-profile/logo",
            files={"logo": ("logo.png", _png("blue"), "image/png")},
        )
        assert replacement.status_code == 200
        assert replacement.json()["logo_url"] != logo_url
        assert not (tmp_path / f"{logo_url.rsplit('/', 1)[-1]}.png").exists()

        removed = client.delete("/api/v1/school-profile/logo")
        assert removed.status_code == 204
        assert client.get("/api/v1/school-profile/public").json()["logo_url"] is None

        invalid_logo = client.post(
            "/api/v1/school-profile/logo",
            files={"logo": ("logo.svg", b"<svg/>", "image/svg+xml")},
        )
        assert invalid_logo.status_code == 415

        app.dependency_overrides[current_user] = lambda: guru
        assert client.get("/api/v1/school-profile").status_code == 403
        assert client.get("/api/v1/school-profile/public").status_code == 200
    finally:
        client.close()
        app.dependency_overrides.clear()
        session.close()
        Base.metadata.drop_all(engine)
        engine.dispose()
