"""Bulk classroom attendance: preview many faces then record selected students."""

from __future__ import annotations

from app.core.face import FaceExtraction
from app.models import DailyAttendance, StudentFace
from app.services.face_enrollment import embedding_hash

from face_support import image_bytes, rotated_vector, unit_vector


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


def _face(embedding, *, index: int = 0, error_code=None, error_message=None):
    return FaceExtraction(
        embedding=embedding,
        model_name="stub",
        quality={
            "engine": "stub",
            "bbox": [10, 10, 60, 60],
            "width": 200,
            "height": 200,
            "det_score": 0.9,
        },
        error_code=error_code,
        error_message=error_message,
    )


def _patch_faces(monkeypatch, faces):
    import app.services.face_attendance as face_attendance

    monkeypatch.setattr(face_attendance, "extract_faces", lambda *a, **k: faces)


def _verify_bulk(client, session_id):
    return client.post(
        "/api/v1/attendance/face/verify-bulk",
        data={"session_id": str(session_id)},
        files={"image": ("grup.jpg", image_bytes((1, 2, 3)), "image/jpeg")},
    )


def _record_bulk(client, session_id, matches):
    return client.post(
        "/api/v1/attendance/face/record-bulk",
        json={"session_id": str(session_id), "matches": matches},
    )


def test_bulk_preview_does_not_record_and_record_saves_selected(face_app, monkeypatch):
    data = face_app.build_school()
    _add_template(face_app.session, data["student"], unit_vector(0), data["admin"])
    _add_template(
        face_app.session, data["other_student"], unit_vector(1), data["admin"]
    )
    _patch_faces(
        monkeypatch,
        [_face(unit_vector(0)), _face(unit_vector(1))],
    )
    client = face_app.as_user(data["teacher_user"])

    preview = _verify_bulk(client, data["session"].id)

    assert preview.status_code == 200, preview.text
    body = preview.json()
    assert body["matched_count"] == 2
    assert [face["status"] for face in body["faces"]] == ["MATCHED", "MATCHED"]
    assert face_app.session.query(DailyAttendance).count() == 0

    recorded = _record_bulk(
        client,
        data["session"].id,
        [
            {"student_id": face["student"]["id"], "similarity": face["similarity"]}
            for face in body["faces"]
        ],
    )

    assert recorded.status_code == 200, recorded.text
    result = recorded.json()
    assert result["recorded_count"] == 2
    assert result["already_count"] == 0
    face_app.session.expire_all()
    rows = face_app.session.query(DailyAttendance).all()
    assert len(rows) == 2
    assert all(row.recording_source == "FACE" for row in rows)


def test_duplicate_faces_are_marked_and_recorded_once(face_app, monkeypatch):
    data = face_app.build_school()
    _add_template(face_app.session, data["student"], unit_vector(0), data["admin"])
    _patch_faces(
        monkeypatch,
        [_face(unit_vector(0)), _face(unit_vector(0), index=1)],
    )
    client = face_app.as_user(data["teacher_user"])

    preview = _verify_bulk(client, data["session"].id)
    body = preview.json()
    assert [face["status"] for face in body["faces"]] == ["MATCHED", "DUPLICATE"]
    assert body["matched_count"] == 1

    student_id = body["faces"][0]["student"]["id"]
    recorded = _record_bulk(
        client,
        data["session"].id,
        [{"student_id": student_id, "similarity": body["faces"][0]["similarity"]}],
    )
    assert recorded.status_code == 200
    assert recorded.json()["recorded_count"] == 1
    assert face_app.session.query(DailyAttendance).count() == 1


def test_ambiguous_and_low_quality_faces_are_reported(face_app, monkeypatch):
    data = face_app.build_school()
    _add_template(face_app.session, data["student"], unit_vector(0), data["admin"])
    _add_template(
        face_app.session, data["other_student"], unit_vector(0), data["admin"]
    )
    _patch_faces(
        monkeypatch,
        [
            _face(unit_vector(0)),
            _face(
                None,
                index=1,
                error_code="FACE_TOO_SMALL",
                error_message="Terlalu kecil",
            ),
        ],
    )
    client = face_app.as_user(data["teacher_user"])

    preview = _verify_bulk(client, data["session"].id)
    body = preview.json()
    assert body["faces"][0]["status"] == "AMBIGUOUS"
    assert body["faces"][1]["status"] == "LOW_QUALITY"
    assert body["matched_count"] == 0
    assert body["unknown_count"] == 2
    assert face_app.session.query(DailyAttendance).count() == 0


def test_second_bulk_record_is_idempotent(face_app, monkeypatch):
    data = face_app.build_school()
    _add_template(face_app.session, data["student"], unit_vector(0), data["admin"])
    _patch_faces(monkeypatch, [_face(unit_vector(0))])
    client = face_app.as_user(data["teacher_user"])
    preview = _verify_bulk(client, data["session"].id).json()
    face = preview["faces"][0]
    payload = [{"student_id": face["student"]["id"], "similarity": face["similarity"]}]

    assert _record_bulk(client, data["session"].id, payload).status_code == 200
    second = _record_bulk(client, data["session"].id, payload)

    assert second.status_code == 200
    assert second.json()["recorded_count"] == 0
    assert second.json()["already_count"] == 1
    assert face_app.session.query(DailyAttendance).count() == 1

    again = _verify_bulk(client, data["session"].id).json()
    assert again["faces"][0]["already_recorded"] is True


def test_cannot_record_student_outside_session_rombel(face_app, monkeypatch):
    data = face_app.build_school()
    _add_template(face_app.session, data["student"], unit_vector(0), data["admin"])
    _patch_faces(monkeypatch, [_face(unit_vector(0))])
    client = face_app.as_user(data["teacher_user"])

    response = _record_bulk(
        client,
        data["session"].id,
        [{"student_id": str(data["outside_student"].id), "similarity": 0.9}],
    )

    assert response.status_code == 422
    assert face_app.session.query(DailyAttendance).count() == 0


def _scan(client, session_id):
    return client.post(
        "/api/v1/attendance/face/scan",
        data={"session_id": str(session_id)},
        files={"image": ("scan.jpg", image_bytes((9, 9, 9)), "image/jpeg")},
    )


def test_scan_frame_returns_matches_without_recording(face_app, monkeypatch):
    data = face_app.build_school()
    _add_template(face_app.session, data["student"], unit_vector(0), data["admin"])
    _patch_faces(monkeypatch, [_face(unit_vector(0))])
    client = face_app.as_user(data["teacher_user"])

    response = _scan(client, data["session"].id)

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["matched_count"] == 1
    assert body["faces"][0]["student"]["id"] == str(data["student"].id)
    assert body["processing_ms"] >= 0
    assert face_app.session.query(DailyAttendance).count() == 0


def test_scan_frame_without_face_is_empty_200(face_app, monkeypatch):
    data = face_app.build_school()
    import app.services.face_attendance as face_attendance
    from app.core.face import FaceValidationError

    def no_face(*args, **kwargs):
        raise FaceValidationError("FACE_NOT_DETECTED", "Tidak terdeteksi")

    monkeypatch.setattr(face_attendance, "extract_faces", no_face)
    client = face_app.as_user(data["teacher_user"])

    response = _scan(client, data["session"].id)

    assert response.status_code == 200
    assert response.json()["faces"] == []
    assert response.json()["processing_ms"] >= 0


def test_scan_frame_rejects_closed_session(face_app, monkeypatch):
    data = face_app.build_school(closed=True)
    _patch_faces(monkeypatch, [_face(unit_vector(0))])
    client = face_app.as_user(data["teacher_user"])

    response = _scan(client, data["session"].id)

    assert response.status_code == 422
