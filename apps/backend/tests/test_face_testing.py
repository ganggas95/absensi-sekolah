"""Admin face-recognition sandbox: detect and show candidates without recording."""

from __future__ import annotations

from app.core.face import FaceExtraction
from app.models import DailyAttendance, StudentFace
from app.services.face_enrollment import embedding_hash

from face_support import image_bytes, unit_vector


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


def _face(embedding, *, error_code=None, error_message=None):
    return FaceExtraction(
        embedding=embedding,
        model_name="stub",
        quality={
            "engine": "stub",
            "bbox": [10, 10, 90, 120],
            "width": 400,
            "height": 300,
            "det_score": 0.91,
            "sharpness": 120,
        },
        error_code=error_code,
        error_message=error_message,
    )


def _patch_faces(monkeypatch, faces):
    import app.services.face_testing as face_testing

    monkeypatch.setattr(face_testing, "extract_faces", lambda *a, **k: faces)


def _test_image(client, **data):
    return client.post(
        "/api/v1/management/face-test",
        data=data,
        files={"image": ("tes.jpg", image_bytes((4, 5, 6)), "image/jpeg")},
    )


def test_face_test_returns_candidates_without_recording(face_app, monkeypatch):
    data = face_app.build_school()
    _add_template(face_app.session, data["student"], unit_vector(0), data["admin"])
    _add_template(
        face_app.session, data["other_student"], unit_vector(1), data["admin"]
    )
    _patch_faces(monkeypatch, [_face(unit_vector(0))])
    client = face_app.as_user(data["admin"])

    response = _test_image(client)

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["count"] == 1
    assert body["matched_count"] == 1
    assert body["candidates_count"] >= 2
    assert body["faces"][0]["status"] == "MATCHED"
    assert body["faces"][0]["candidates"][0]["student"]["id"] == str(data["student"].id)
    assert face_app.session.query(DailyAttendance).count() == 0


def test_face_test_reports_low_quality_and_unknown(face_app, monkeypatch):
    data = face_app.build_school()
    _add_template(face_app.session, data["student"], unit_vector(0), data["admin"])
    _patch_faces(
        monkeypatch,
        [
            _face(None, error_code="FACE_TOO_BLURRY", error_message="Terlalu blur"),
            _face(unit_vector(1)),
        ],
    )
    client = face_app.as_user(data["admin"])

    response = _test_image(client)
    body = response.json()

    assert body["count"] == 2
    assert body["faces"][0]["status"] == "LOW_QUALITY"
    assert body["faces"][0]["reason"] == "FACE_TOO_BLURRY"
    assert body["faces"][1]["status"] in {"NO_MATCH", "AMBIGUOUS"}
    assert body["faces"][1]["candidates"]


def test_face_test_is_admin_only(face_app, monkeypatch):
    data = face_app.build_school()
    _patch_faces(monkeypatch, [_face(unit_vector(0))])

    response = _test_image(face_app.as_user(data["teacher_user"]))

    assert response.status_code == 403


def test_face_test_rombel_filter_and_threshold_override(face_app, monkeypatch):
    data = face_app.build_school()
    _add_template(face_app.session, data["student"], unit_vector(0), data["admin"])
    _patch_faces(monkeypatch, [_face(unit_vector(0))])
    client = face_app.as_user(data["admin"])

    response = _test_image(
        client,
        rombel_id=str(data["other_rombel"].id),
        threshold="0.99",
        margin="0.01",
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["threshold"] == 0.99
    assert body["candidates_count"] == 1  # only the outside student in the other rombel
    assert body["faces"][0]["status"] == "NO_MATCH"


def _frame(client, **data):
    return client.post(
        "/api/v1/management/face-test/frame",
        data=data,
        files={"image": ("frame.jpg", image_bytes((7, 8, 9)), "image/jpeg")},
    )


def test_frame_returns_primary_and_is_side_effect_free(face_app, monkeypatch):
    data = face_app.build_school()
    _add_template(face_app.session, data["student"], unit_vector(0), data["admin"])
    _patch_faces(
        monkeypatch,
        [
            _face(unit_vector(0)),
            FaceExtraction(
                embedding=None,
                model_name="stub",
                quality={
                    "engine": "stub",
                    "bbox": [200, 10, 260, 70],
                    "width": 640,
                    "height": 480,
                },
                error_code="FACE_TOO_SMALL",
                error_message="Terlalu kecil",
            ),
        ],
    )
    client = face_app.as_user(data["admin"])

    response = _frame(client, threshold="0.4", margin="0.05")

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["primary"]["status"] == "MATCHED"
    assert body["primary"]["student"]["id"] == str(data["student"].id)
    assert len(body["faces"]) == 2
    assert body["processing_ms"] >= 0
    assert face_app.session.query(DailyAttendance).count() == 0


def test_frame_without_face_is_empty_200(face_app, monkeypatch):
    data = face_app.build_school()
    import app.services.face_testing as face_testing
    from app.core.face import FaceValidationError

    def no_face(*args, **kwargs):
        raise FaceValidationError("FACE_NOT_DETECTED", "Wajah tidak terdeteksi")

    monkeypatch.setattr(face_testing, "extract_faces", no_face)
    client = face_app.as_user(data["admin"])

    response = _frame(client)

    assert response.status_code == 200
    body = response.json()
    assert body["primary"] is None
    assert body["faces"] == []
    assert "tidak terdeteksi" in (body["message"] or "").lower()


def test_frame_is_admin_only(face_app, monkeypatch):
    data = face_app.build_school()
    _patch_faces(monkeypatch, [_face(unit_vector(0))])

    response = _frame(face_app.as_user(data["teacher_user"]))

    assert response.status_code == 403
