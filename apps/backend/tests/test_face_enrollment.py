"""Enrollment, listing, and deletion of student face templates."""

from uuid import uuid4

from app.core.face import FaceEngineUnavailable
from app.models import FaceAuditLog, StudentFace

from face_support import image_bytes


def _enroll(client, student_id, images):
    files = [("images", (name, payload, "image/jpeg")) for name, payload in images]
    return client.post(
        f"/api/v1/management/students/{student_id}/faces/enroll", files=files
    )


def test_enroll_stores_normalized_embeddings_and_hides_vectors(face_app):
    data = face_app.build_school()
    client = face_app.as_user(data["admin"])
    student = data["student"]

    response = _enroll(
        client,
        student.id,
        [("a.jpg", image_bytes((120, 30, 30))), ("b.jpg", image_bytes((30, 120, 30)))],
    )

    assert response.status_code == 201
    body = response.json()
    assert body["enrolled_count"] == 2
    assert body["template_count"] == 2
    assert len(body["results"]) == 2
    assert all(result["stored"] for result in body["results"])

    templates = face_app.session.query(StudentFace).all()
    assert len(templates) == 2
    for template in templates:
        assert len(template.embedding) == 128
        norm = sum(float(value) ** 2 for value in template.embedding) ** 0.5
        assert abs(norm - 1.0) < 1e-6
        assert len(template.embedding_hash) == 64

    listing = client.get(f"/api/v1/management/students/{student.id}/faces")
    assert listing.status_code == 200
    payload = listing.json()
    assert payload["count"] == 2
    assert payload["max_templates"] == 5
    for item in payload["items"]:
        assert "embedding" not in item
        assert item["source"] == "ADMIN_UPLOAD"


def test_enrollment_is_admin_only(face_app):
    data = face_app.build_school()

    response = _enroll(
        face_app.as_user(data["teacher_user"]),
        data["student"].id,
        [("a.jpg", image_bytes((10, 10, 10)))],
    )

    assert response.status_code == 403
    assert face_app.session.query(StudentFace).count() == 0


def test_partial_success_and_duplicate_detection(face_app):
    data = face_app.build_school()
    client = face_app.as_user(data["admin"])
    first = image_bytes((50, 50, 200))

    assert _enroll(client, data["student"].id, [("a.jpg", first)]).status_code == 201
    response = _enroll(
        client,
        data["student"].id,
        [("again.jpg", first), ("b.jpg", image_bytes((200, 50, 50)))],
    )

    assert response.status_code == 201
    body = response.json()
    assert body["enrolled_count"] == 1
    assert body["template_count"] == 2
    codes = [result.get("code") for result in body["results"]]
    assert "FACE_DUPLICATE_TEMPLATE" in codes


def test_duplicate_only_request_is_rejected(face_app):
    data = face_app.build_school()
    client = face_app.as_user(data["admin"])
    photo = image_bytes((70, 70, 70))

    assert _enroll(client, data["student"].id, [("a.jpg", photo)]).status_code == 201
    response = _enroll(client, data["student"].id, [("a.jpg", photo)])

    assert response.status_code == 422
    assert "Tidak ada foto wajah yang valid" in response.json()["detail"]


def test_invalid_image_is_reported_per_file(face_app):
    data = face_app.build_school()
    client = face_app.as_user(data["admin"])

    response = _enroll(
        client,
        data["student"].id,
        [("broken.jpg", b"not an image")],
    )

    assert response.status_code == 422
    assert "Tidak ada foto wajah yang valid" in response.json()["detail"]
    assert face_app.session.query(StudentFace).count() == 0


def test_rejects_unsupported_content_type(face_app):
    data = face_app.build_school()
    response = face_app.client.post(
        f"/api/v1/management/students/{data['student'].id}/faces/enroll",
        files=[("images", ("a.txt", b"hello", "text/plain"))],
    )

    assert response.status_code == 415


def test_rejects_too_many_files(face_app):
    data = face_app.build_school()
    files = [
        ("images", (f"{index}.jpg", image_bytes((index, 10, 10)), "image/jpeg"))
        for index in range(6)
    ]
    response = face_app.client.post(
        f"/api/v1/management/students/{data['student'].id}/faces/enroll",
        files=files,
    )

    assert response.status_code == 422
    assert "Maksimal 5" in response.json()["detail"]


def test_rejects_oversized_file(face_app, face_settings):
    face_settings(FACE_UPLOAD_MAX_BYTES=10)
    data = face_app.build_school()

    response = face_app.client.post(
        f"/api/v1/management/students/{data['student'].id}/faces/enroll",
        files=[("images", ("a.jpg", image_bytes((10, 10, 10)), "image/jpeg"))],
    )

    assert response.status_code == 413


def test_template_limit_is_enforced(face_app, face_settings):
    face_settings(FACE_MAX_TEMPLATES_PER_STUDENT=1)
    data = face_app.build_school()
    client = face_app.as_user(data["admin"])

    first = _enroll(client, data["student"].id, [("a.jpg", image_bytes((1, 2, 3)))])
    assert first.status_code == 201

    second = _enroll(client, data["student"].id, [("b.jpg", image_bytes((4, 5, 6)))])
    assert second.status_code == 422
    assert "Batas maksimum" in second.json()["detail"]

    batch = _enroll(
        client,
        data["other_student"].id,
        [("c.jpg", image_bytes((7, 8, 9))), ("d.jpg", image_bytes((9, 8, 7)))],
    )
    assert batch.status_code == 201
    assert batch.json()["enrolled_count"] == 1
    assert batch.json()["results"][1]["code"] == "FACE_MAX_TEMPLATES_REACHED"


def test_delete_and_purge_templates(face_app):
    data = face_app.build_school()
    client = face_app.as_user(data["admin"])
    created = _enroll(
        client,
        data["student"].id,
        [("a.jpg", image_bytes((11, 22, 33))), ("b.jpg", image_bytes((44, 55, 66)))],
    ).json()
    first_id = created["results"][0]["face_id"]

    deleted = client.delete(
        f"/api/v1/management/students/{data['student'].id}/faces/{first_id}"
    )
    assert deleted.status_code == 204
    assert (
        client.get(f"/api/v1/management/students/{data['student'].id}/faces").json()[
            "count"
        ]
        == 1
    )

    missing = client.delete(
        f"/api/v1/management/students/{data['student'].id}/faces/{first_id}"
    )
    assert missing.status_code == 404

    purged = client.delete(f"/api/v1/management/students/{data['student'].id}/faces")
    assert purged.status_code == 204
    assert (
        client.get(f"/api/v1/management/students/{data['student'].id}/faces").json()[
            "count"
        ]
        == 0
    )

    actions = [row.action for row in face_app.session.query(FaceAuditLog).all()]
    assert "ENROLL" in actions
    assert "DELETE" in actions
    assert "PURGE" in actions


def test_deleting_another_students_template_is_rejected(face_app):
    data = face_app.build_school()
    client = face_app.as_user(data["admin"])
    created = _enroll(
        client, data["student"].id, [("a.jpg", image_bytes((12, 34, 56)))]
    ).json()
    face_id = created["results"][0]["face_id"]

    response = client.delete(
        f"/api/v1/management/students/{data['other_student'].id}/faces/{face_id}"
    )

    assert response.status_code == 404


def test_inactive_student_cannot_be_enrolled(face_app):
    data = face_app.build_school()
    data["student"].is_active = False
    face_app.session.commit()

    response = _enroll(
        face_app.as_user(data["admin"]),
        data["student"].id,
        [("a.jpg", image_bytes((13, 57, 91)))],
    )

    assert response.status_code == 422
    assert "tidak aktif" in response.json()["detail"]


def test_enroll_from_stored_profile_photo(face_app, monkeypatch, tmp_path):
    data = face_app.build_school()
    photo_path = tmp_path / "profile.jpg"
    photo_path.write_bytes(image_bytes((90, 90, 20)))
    data["student"].photo_url = f"/management/students/photos/{uuid4()}"
    face_app.session.commit()

    import app.services.face_enrollment as enrollment

    monkeypatch.setattr(enrollment, "photo_path_from_url", lambda _: photo_path)
    response = face_app.client.post(
        f"/api/v1/management/students/{data['student'].id}/faces/enroll-from-photo"
    )

    assert response.status_code == 201
    body = response.json()
    assert body["template_count"] == 1
    template = face_app.session.query(StudentFace).one()
    assert template.source == "PHOTO_IMPORT"


def test_enroll_from_missing_profile_photo_returns_404(face_app):
    data = face_app.build_school()
    data["student"].photo_url = None
    face_app.session.commit()

    response = face_app.client.post(
        f"/api/v1/management/students/{data['student'].id}/faces/enroll-from-photo"
    )

    assert response.status_code == 404


def test_engine_unavailable_maps_to_503(face_app, monkeypatch):
    data = face_app.build_school()

    def unavailable(_, **kwargs):
        raise FaceEngineUnavailable()

    import app.services.face_enrollment as enrollment

    monkeypatch.setattr(enrollment, "extract_face_embedding", unavailable)
    response = _enroll(
        face_app.as_user(data["admin"]),
        data["student"].id,
        [("a.jpg", image_bytes((21, 43, 65)))],
    )

    assert response.status_code == 503
    assert response.json()["code"] == "FACE_ENGINE_UNAVAILABLE"


def test_low_sharpness_enrollment_is_allowed_with_warning(face_app, monkeypatch):
    data = face_app.build_school()
    seen = {}

    def extract(content, *, min_sharpness=None):
        seen["min_sharpness"] = min_sharpness
        from app.core.face import FaceExtraction

        return FaceExtraction(
            embedding=[1.0] + [0.0] * 127,
            model_name="stub",
            quality={"engine": "stub", "sharpness": 8.5},
        )

    import app.services.face_enrollment as enrollment

    monkeypatch.setattr(enrollment, "extract_face_embedding", extract)
    response = _enroll(
        face_app.as_user(data["admin"]),
        data["student"].id,
        [("soft.jpg", image_bytes((23, 45, 67)))],
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["enrolled_count"] == 1
    from app.core.config import get_settings

    assert seen["min_sharpness"] == get_settings().face_enroll_min_sharpness
    assert "kurang tajam" in (body["results"][0]["message"] or "")
    assert face_app.session.query(StudentFace).count() == 1
