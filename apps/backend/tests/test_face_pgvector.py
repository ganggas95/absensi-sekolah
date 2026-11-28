"""PostgreSQL/pgvector integration for the face matching query.

Skipped unless ``FACE_TEST_PG_URL`` points at a disposable database with the
``vector`` extension available (the CI workflow and ``docs/face-attendance.md``
show how to run it). The unit tests exercise the same semantics through the
SQLite fallback.
"""

from __future__ import annotations

import os
import uuid

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.db import Base
from app.models import Student, StudentFace
from app.services.face_attendance import best_student_matches
from app.services.face_enrollment import embedding_hash

from face_support import rotated_vector, unit_vector

PG_URL = os.getenv("FACE_TEST_PG_URL")
pytestmark = pytest.mark.skipif(not PG_URL, reason="FACE_TEST_PG_URL is not configured")


@pytest.fixture(scope="module")
def pg_engine():
    admin = create_engine(PG_URL, isolation_level="AUTOCOMMIT")
    schema = f"face_test_{uuid.uuid4().hex[:8]}"
    with admin.connect() as connection:
        connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    engine = create_engine(
        PG_URL, connect_args={"options": f"-csearch_path={schema},public"}
    )
    try:
        yield engine
    finally:
        engine.dispose()
        with admin.connect() as connection:
            connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        admin.dispose()


@pytest.fixture
def pg_session(pg_engine):
    Base.metadata.create_all(pg_engine)
    session = sessionmaker(bind=pg_engine, autoflush=False, autocommit=False)()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(pg_engine)


def _student(db, name: str) -> Student:
    student = Student(full_name=name)
    db.add(student)
    db.commit()
    return student


def _template(db, student: Student, embedding: list[float]) -> StudentFace:
    row = StudentFace(
        student_id=student.id,
        embedding=embedding,
        embedding_hash=embedding_hash(embedding),
        model_name="stub",
        source="ADMIN_UPLOAD",
    )
    db.add(row)
    db.commit()
    return row


def test_vector_roundtrip(pg_session):
    student = _student(pg_session, "Siswa PG")
    _template(pg_session, student, unit_vector(0))
    pg_session.expire_all()

    stored = pg_session.query(StudentFace).one().embedding
    assert len(stored) == 128
    assert stored[0] == pytest.approx(1.0)


def test_hnsw_index_is_created(pg_session):
    indexes = (
        pg_session.execute(
            text("SELECT indexname FROM pg_indexes WHERE tablename = 'student_faces'")
        )
        .scalars()
        .all()
    )

    assert "ix_student_faces_embedding_hnsw" in indexes


def test_aggregates_templates_per_student_in_sql(pg_session):
    student_a = _student(pg_session, "Siswa A")
    student_b = _student(pg_session, "Siswa B")
    for cosine in (0.98, 0.97, 0.96):
        _template(pg_session, student_a, rotated_vector(cosine))
    _template(pg_session, student_b, rotated_vector(0.90))

    matches = best_student_matches(
        pg_session, unit_vector(0), [student_a.id, student_b.id], limit=2
    )

    assert [student_id for student_id, _ in matches] == [
        student_a.id,
        student_b.id,
    ]
    assert 1.0 - matches[0][1] == pytest.approx(0.98, abs=1e-4)
    assert 1.0 - matches[1][1] == pytest.approx(0.90, abs=1e-4)


def test_exact_mode_matches_index_mode(pg_session, monkeypatch):
    student_a = _student(pg_session, "Siswa A2")
    student_b = _student(pg_session, "Siswa B2")
    _template(pg_session, student_a, rotated_vector(0.80))
    _template(pg_session, student_b, rotated_vector(0.60))

    indexed = best_student_matches(
        pg_session, unit_vector(0), [student_a.id, student_b.id], limit=2
    )

    monkeypatch.setenv("FACE_USE_VECTOR_INDEX", "false")
    get_settings.cache_clear()
    try:
        exact = best_student_matches(
            pg_session, unit_vector(0), [student_a.id, student_b.id], limit=2
        )
    finally:
        get_settings.cache_clear()

    assert [student_id for student_id, _ in indexed] == [
        student_id for student_id, _ in exact
    ]
