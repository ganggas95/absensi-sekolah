"""Face verification inside an open KBM attendance session."""

from datetime import datetime, time, timezone

from app.core.face import FaceEngineUnavailable, FaceExtraction, FaceValidationError
from app.models import DailyAttendance, StudentFace
from app.services.face_enrollment import embedding_hash

from face_support import image_bytes, rotated_vector, unit_vector


def _enroll(client, student_id, images):
    return client.post(
        f"/api/v1/management/students/{student_id}/faces/enroll",
        files=[("images", (name, payload, "image/jpeg")) for name, payload in images],
    )


def _verify(client, session_id, payload=None):
    return client.post(
        "/api/v1/attendance/face/verify",
        data={"session_id": str(session_id)},
        files={
            "image": (
                "capture.jpg",
                payload if payload is not None else image_bytes((1, 2, 3)),
                "image/jpeg",
            )
        },
    )


def _add_template(db, student, embedding, admin):
    row = StudentFace(
        student_id=student.id,
        embedding=embedding,
        embedding_hash=embedding_hash(embedding),
        model_name="stub",
        source="ADMIN_UPLOAD",
        quality={"engine": "stub"},
        created_by=admin.id,
    )
    db.add(row)
    db.commit()
    return row


def _patch_embedding(monkeypatch, embedding):
    import app.services.face_attendance as face_attendance

    monkeypatch.setattr(
        face_attendance,
        "extract_face_embedding",
        lambda _: FaceExtraction(
            embedding=embedding, model_name="stub", quality={"engine": "stub"}
        ),
    )


def _patch_embedding_error(monkeypatch, error):
    import app.services.face_attendance as face_attendance

    def explode(_):
        raise error

    monkeypatch.setattr(face_attendance, "extract_face_embedding", explode)


def test_matches_student_with_three_templates(face_app):
    data = face_app.build_school()
    student = data["student"]
    proof = image_bytes((200, 10, 10))
    _enroll(
        face_app.as_user(data["admin"]),
        student.id,
        [
            ("a.jpg", proof),
            ("b.jpg", image_bytes((10, 200, 10))),
            ("c.jpg", image_bytes((10, 10, 200))),
        ],
    )
    _enroll(
        face_app.as_user(data["admin"]),
        data["other_student"].id,
        [("d.jpg", image_bytes((120, 120, 10)))],
    )
    face_app.session.expire_all()

    response = _verify(
        face_app.as_user(data["teacher_user"]), data["session"].id, proof
    )

    assert response.status_code == 200
    body = response.json()
    assert body["matched"] is True, body
    assert body["reason"] == "MATCHED"
    assert body["student"]["id"] == str(student.id)
    assert body["similarity"] is not None and body["similarity"] > 0.99
    assert body["attendance"]["recording_source"] == "FACE"
    assert body["attendance"]["student_name"] == student.full_name
    assert body["already_recorded"] is False

    face_app.session.expire_all()
    record = face_app.session.query(DailyAttendance).one()
    assert record.recording_source == "FACE"
    assert record.face_similarity is not None


def test_margin_is_between_students_not_templates(face_app, monkeypatch):
    """Regression for the P0 bug: two nearest rows belonged to the same student."""

    data = face_app.build_school()
    query = unit_vector(0)
    # Student A owns the three nearest rows (0.98/0.97/0.96) while student B is
    # farther (0.90). Ranking rows would report a ~0.01 margin and reject.
    for cosine in (0.98, 0.97, 0.96):
        _add_template(
            face_app.session,
            data["student"],
            rotated_vector(cosine),
            data["admin"],
        )
    _add_template(
        face_app.session,
        data["other_student"],
        rotated_vector(0.90),
        data["admin"],
    )
    _patch_embedding(monkeypatch, query)

    response = _verify(face_app.as_user(data["teacher_user"]), data["session"].id)

    assert response.status_code == 200
    body = response.json()
    assert body["reason"] == "MATCHED", body
    assert body["student"]["id"] == str(data["student"].id)
    assert 0.97 <= body["similarity"] <= 1.0


def test_below_threshold_is_no_match(face_app, monkeypatch):
    data = face_app.build_school()
    _add_template(face_app.session, data["student"], rotated_vector(0.2), data["admin"])
    _patch_embedding(monkeypatch, unit_vector(0))

    response = _verify(face_app.as_user(data["teacher_user"]), data["session"].id)

    assert response.status_code == 200
    body = response.json()
    assert body["matched"] is False
    assert body["reason"] == "NO_MATCH"
    assert body["student"] is None
    face_app.session.expire_all()
    assert face_app.session.query(DailyAttendance).count() == 0


def test_ambiguous_faces_are_rejected(face_app, monkeypatch):
    data = face_app.build_school()
    _add_template(
        face_app.session, data["student"], rotated_vector(0.98), data["admin"]
    )
    _add_template(
        face_app.session, data["other_student"], rotated_vector(0.975), data["admin"]
    )
    _patch_embedding(monkeypatch, unit_vector(0))

    response = _verify(face_app.as_user(data["teacher_user"]), data["session"].id)

    assert response.status_code == 200
    body = response.json()
    assert body["matched"] is False
    assert body["reason"] == "AMBIGUOUS"
    face_app.session.expire_all()
    assert face_app.session.query(DailyAttendance).count() == 0


def test_no_enrolled_faces(face_app):
    data = face_app.build_school()

    response = _verify(face_app.as_user(data["teacher_user"]), data["session"].id)

    assert response.status_code == 200
    body = response.json()
    assert body["matched"] is False
    assert body["reason"] == "NO_ENROLLED_FACES"


def test_candidates_are_limited_to_the_schedule_rombel(face_app, monkeypatch):
    data = face_app.build_school()
    _add_template(
        face_app.session,
        data["outside_student"],
        unit_vector(0),
        data["admin"],
    )
    _patch_embedding(monkeypatch, unit_vector(0))

    response = _verify(face_app.as_user(data["teacher_user"]), data["session"].id)

    assert response.status_code == 200
    assert response.json()["reason"] == "NO_ENROLLED_FACES"


def test_inactive_student_is_excluded(face_app, monkeypatch):
    data = face_app.build_school()
    _add_template(face_app.session, data["student"], unit_vector(0), data["admin"])
    data["student"].is_active = False
    face_app.session.commit()
    _patch_embedding(monkeypatch, unit_vector(0))

    response = _verify(face_app.as_user(data["teacher_user"]), data["session"].id)

    assert response.status_code == 200
    assert response.json()["reason"] == "NO_ENROLLED_FACES"


def test_late_schedule_records_terlambat(face_app, monkeypatch):
    data = face_app.build_school(start_time=time(0, 0), end_time=time(23, 59))
    _add_template(face_app.session, data["student"], unit_vector(0), data["admin"])
    _patch_embedding(monkeypatch, unit_vector(0))

    response = _verify(face_app.as_user(data["teacher_user"]), data["session"].id)

    assert response.status_code == 200
    body = response.json()
    assert body["matched"] is True
    assert body["attendance"]["status"] == "TERLAMBAT"


def test_already_recorded_is_idempotent(face_app, monkeypatch):
    data = face_app.build_school()
    _add_template(face_app.session, data["student"], unit_vector(0), data["admin"])
    face_app.session.add(
        DailyAttendance(
            student_id=data["student"].id,
            schedule_event_id=data["schedule"].id,
            date=data["session"].session_date,
            status="HADIR",
            check_in_time=datetime.now(timezone.utc),
        )
    )
    face_app.session.commit()
    _patch_embedding(monkeypatch, unit_vector(0))

    response = _verify(face_app.as_user(data["teacher_user"]), data["session"].id)

    assert response.status_code == 200
    body = response.json()
    assert body["matched"] is True
    assert body["already_recorded"] is True
    assert "sudah tercatat" in body["message"]
    face_app.session.expire_all()
    assert face_app.session.query(DailyAttendance).count() == 1


def test_closed_session_is_rejected(face_app):
    data = face_app.build_school(closed=True)

    response = _verify(face_app.as_user(data["teacher_user"]), data["session"].id)

    assert response.status_code == 422
    assert response.json()["detail"] == "Sesi absensi sudah ditutup"


def test_other_teacher_cannot_verify(face_app):
    data = face_app.build_school()

    response = _verify(face_app.as_user(data["other_teacher_user"]), data["session"].id)

    assert response.status_code == 403


def test_admin_can_verify(face_app):
    data = face_app.build_school()
    proof = image_bytes((40, 80, 120))
    _enroll(face_app.as_user(data["admin"]), data["student"].id, [("a.jpg", proof)])
    face_app.session.expire_all()

    response = _verify(face_app.as_user(data["admin"]), data["session"].id, proof)

    assert response.status_code == 200
    assert response.json()["matched"] is True


def test_quality_errors_return_422_with_code(face_app, monkeypatch):
    data = face_app.build_school()
    _patch_embedding_error(
        monkeypatch,
        FaceValidationError("FACE_TOO_BLURRY", "Foto terlalu blur."),
    )

    response = _verify(face_app.as_user(data["teacher_user"]), data["session"].id)

    assert response.status_code == 422
    assert response.json() == {
        "detail": "Foto terlalu blur.",
        "code": "FACE_TOO_BLURRY",
    }


def test_engine_unavailable_returns_503(face_app, monkeypatch):
    data = face_app.build_school()
    _patch_embedding_error(monkeypatch, FaceEngineUnavailable())

    response = _verify(face_app.as_user(data["teacher_user"]), data["session"].id)

    assert response.status_code == 503
    assert response.json()["code"] == "FACE_ENGINE_UNAVAILABLE"


def test_upload_validation(face_app, face_settings):
    data = face_app.build_school()
    client = face_app.as_user(data["teacher_user"])

    wrong_type = client.post(
        "/api/v1/attendance/face/verify",
        data={"session_id": str(data["session"].id)},
        files={"image": ("face.txt", b"hello", "text/plain")},
    )
    assert wrong_type.status_code == 415

    face_settings(FACE_UPLOAD_MAX_BYTES=10)
    oversized = client.post(
        "/api/v1/attendance/face/verify",
        data={"session_id": str(data["session"].id)},
        files={"image": ("face.jpg", image_bytes((1, 1, 1)), "image/jpeg")},
    )
    assert oversized.status_code == 413
