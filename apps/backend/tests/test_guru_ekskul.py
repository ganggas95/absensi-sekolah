from datetime import date, time, timedelta
from uuid import UUID, uuid4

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
    ExtracurricularAdvisor,
    ExtracurricularGrade,
    ExtracurricularMeeting,
    ExtracurricularParticipant,
    ExtracurricularSchedule,
    ReportCard,
    ReportStatus,
    Role,
    Rombel,
    ScheduleEvent,
    ScheduleEventType,
    Semester,
    Student,
    Subject,
    Teacher,
    User,
)
from app.services.attendance_records import local_today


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


def _school(session):
    admin = User(
        username=f"admin-{uuid4().hex[:6]}",
        hashed_password="unused",
        full_name="Admin Ekskul",
        role=Role.ADMIN,
    )
    guru = User(
        username=f"guru-{uuid4().hex[:6]}",
        hashed_password="unused",
        full_name="Pembina Ekskul",
        role=Role.GURU_EKSKUL,
    )
    other_guru = User(
        username=f"guru-lain-{uuid4().hex[:6]}",
        hashed_password="unused",
        full_name="Guru Lain",
        role=Role.GURU,
    )
    year = AcademicYear(year_name=f"TA-{uuid4().hex[:6]}", is_active=True)
    rombel = Rombel(name="VII A", academic_year=year)
    subject = Subject(code=f"MP-{uuid4().hex[:6]}", name=f"Mapel {uuid4().hex[:6]}")
    activity = Extracurricular(academic_year=year, name=f"Ekskul {uuid4().hex[:6]}")
    student = Student(
        nisn=f"1{uuid4().int % 10**9:09d}",
        full_name="Siswa Satu",
        rombel=rombel,
    )
    student2 = Student(
        nisn=f"2{uuid4().int % 10**9:09d}",
        full_name="Siswa Dua",
        rombel=rombel,
    )
    student3 = Student(
        nisn=f"3{uuid4().int % 10**9:09d}",
        full_name="Siswa Tiga",
        rombel=rombel,
    )
    teacher = Teacher(user=guru, nip=f"NIP-{uuid4().hex[:6]}")
    other_teacher = Teacher(user=other_guru, nip=f"NIP-{uuid4().hex[:6]}")
    session.add_all(
        [
            admin,
            guru,
            other_guru,
            year,
            rombel,
            subject,
            activity,
            student,
            student2,
            student3,
            teacher,
            other_teacher,
        ]
    )
    session.commit()
    return {
        "admin": admin,
        "guru": guru,
        "other_guru": other_guru,
        "teacher": teacher,
        "other_teacher": other_teacher,
        "year": year,
        "rombel": rombel,
        "subject": subject,
        "activity": activity,
        "students": [student, student2, student3],
    }


def _as_user(client, user):
    app.dependency_overrides[current_user] = lambda: user
    return client


def _first_past_matching_weekday(weekday: int):
    today = local_today()
    days = (today.weekday() - weekday) % 7
    return today - timedelta(days=days)


def test_ekskul_workspace_attendance_grades_and_access():
    client, db = _client()
    data = _school(db)
    admin, guru, activity = data["admin"], data["guru"], data["activity"]
    students = data["students"]
    try:
        _as_user(client, admin)
        response = client.post(
            f"/api/v1/extracurriculars/{activity.id}/advisors",
            json={"teacher_id": str(data["teacher"].id)},
        )
        assert response.status_code == 201, response.text
        response = client.post(
            f"/api/v1/extracurriculars/{activity.id}/participants",
            json={"student_ids": [str(student.id) for student in students[:2]]},
        )
        assert response.status_code == 201, response.text

        next_year = AcademicYear(year_name=f"TA-BARU-{uuid4().hex[:6]}", is_active=False)
        db.add(next_year)
        db.commit()
        moving_year = client.put(
            f"/api/v1/management/extracurriculars/{activity.id}",
            json={"academic_year_id": str(next_year.id)},
        )
        assert moving_year.status_code == 409
        assert "pembina" in moving_year.json()["detail"]

        day = local_today().weekday()
        created_schedule = client.post(
            "/api/v1/extracurriculars/schedules",
            json={
                "extracurricular_id": str(activity.id),
                "day_of_week": day,
                "start_time": "15:00:00",
                "end_time": "16:00:00",
                "location": "Lapangan",
            },
        )
        assert created_schedule.status_code == 201, created_schedule.text

        _as_user(client, guru)
        mine = client.get("/api/v1/extracurriculars/mine")
        assert mine.status_code == 200
        assert [item["id"] for item in mine.json()] == [str(activity.id)]
        assert mine.json()[0]["active_participant_count"] == 2

        schedules = client.get(
            "/api/v1/extracurriculars/schedules",
            params={"extracurricular_id": str(activity.id)},
        )
        assert schedules.status_code == 200
        schedule_id = schedules.json()[0]["id"]

        created_meeting = client.post(
            f"/api/v1/extracurriculars/{activity.id}/meetings",
            json={
                "meeting_date": local_today().isoformat(),
                "schedule_id": schedule_id,
            },
        )
        assert created_meeting.status_code == 201, created_meeting.text
        meeting = created_meeting.json()
        assert meeting["total_students"] == 2
        assert meeting["recorded_students"] == 0
        assert all(row["status"] is None for row in meeting["attendance"])

        # Peserta baru tidak mengubah snapshot pertemuan yang sudah dibuka.
        _as_user(client, admin)
        added = client.post(
            f"/api/v1/extracurriculars/{activity.id}/participants",
            json={"student_ids": [str(students[2].id)]},
        )
        assert added.status_code == 201
        _as_user(client, guru)
        assert len(client.get(f"/api/v1/extracurriculars/meetings/{meeting['id']}").json()["attendance"]) == 2

        attendance = client.put(
            f"/api/v1/extracurriculars/meetings/{meeting['id']}/attendance",
            json={
                "entries": [
                    {
                        "student_id": meeting["attendance"][0]["student_id"],
                        "status": "HADIR",
                    },
                    {
                        "student_id": meeting["attendance"][1]["student_id"],
                        "status": "SAKIT",
                        "note": "Surat dokter",
                    },
                ]
            },
        )
        assert attendance.status_code == 200, attendance.text
        detail = attendance.json()
        assert detail["recorded_students"] == 2
        assert {row["status"] for row in detail["attendance"]} == {"HADIR", "SAKIT"}
        assert any(row["note"] == "Surat dokter" for row in detail["attendance"])

        deleting_recorded = client.delete(
            f"/api/v1/extracurriculars/meetings/{meeting['id']}"
        )
        assert deleting_recorded.status_code == 409

        future = local_today() + timedelta(days=1)
        rejected_future = client.post(
            f"/api/v1/extracurriculars/{activity.id}/meetings",
            json={
                "meeting_date": future.isoformat(),
                "start_time": "15:00:00",
                "end_time": "16:00:00",
            },
        )
        assert rejected_future.status_code == 422

        # Pertemuan kosong boleh dihapus.
        blank_date = local_today() - timedelta(days=1)
        blank = client.post(
            f"/api/v1/extracurriculars/{activity.id}/meetings",
            json={
                "meeting_date": blank_date.isoformat(),
                "start_time": "17:00:00",
                "end_time": "18:00:00",
            },
        )
        assert blank.status_code == 201, blank.text
        assert client.delete(
            f"/api/v1/extracurriculars/meetings/{blank.json()['id']}"
        ).status_code == 204

        grades = client.get(
            f"/api/v1/extracurriculars/{activity.id}/grades",
            params={"semester": "GANJIL"},
        )
        assert grades.status_code == 200
        assert {row["full_name"] for row in grades.json()["items"]} == {
            "Siswa Satu",
            "Siswa Dua",
            "Siswa Tiga",
        }
        saved = client.put(
            f"/api/v1/extracurriculars/{activity.id}/grades",
            params={"semester": "GANJIL"},
            json={
                "items": [
                    {
                        "student_id": str(students[0].id),
                        "score": "A",
                        "description": "Aktif",
                    },
                    {"student_id": str(students[1].id), "score": "B"},
                ]
            },
        )
        assert saved.status_code == 200, saved.text
        assert {row["score"] for row in saved.json()["items"] if row["score"]} == {
            "A",
            "B",
        }

        # Peran Guru Ekskul tidak boleh membuka absensi mapel.
        denied_mapel = client.get("/api/v1/attendance/daily/schedules")
        assert denied_mapel.status_code == 403

        # Guru lain yang tidak ditugaskan tidak dapat membuka kegiatan.
        _as_user(client, data["other_guru"])
        assert client.get("/api/v1/extracurriculars/mine").json() == []
        assert client.get(
            f"/api/v1/extracurriculars/{activity.id}/grades",
            params={"semester": "GANJIL"},
        ).status_code == 403

        # Rapor final mengunci nilai siswa tersebut.
        card = ReportCard(
            academic_year_id=data["year"].id,
            semester=Semester.GANJIL,
            student_id=students[0].id,
            rombel_id=data["rombel"].id,
            student_name=students[0].full_name,
            rombel_name=data["rombel"].name,
            status=ReportStatus.FINAL,
        )
        db.add(card)
        db.commit()
        _as_user(client, guru)
        locked = client.put(
            f"/api/v1/extracurriculars/{activity.id}/grades",
            params={"semester": "GANJIL"},
            json={
                "items": [
                    {"student_id": str(students[0].id), "score": "C"},
                ]
            },
        )
        assert locked.status_code == 409
        assert "final" in locked.json()["detail"]

        _as_user(client, admin)
        suggestions = client.get(
            f"/api/v1/erapor/cards/{students[0].id}/extracurricular-suggestions",
            params={
                "academic_year_id": str(data["year"].id),
                "semester": "GANJIL",
            },
        )
        assert suggestions.status_code == 200
        assert suggestions.json()[0]["score"] == "A"
        assert suggestions.json()[0]["name"] == activity.name
    finally:
        app.dependency_overrides.clear()
        db.close()


def test_schedule_conflicts_and_role_gate():
    client, db = _client()
    data = _school(db)
    admin, activity = data["admin"], data["activity"]
    teacher = data["teacher"]
    monday = 0
    try:
        db.add(
            ExtracurricularAdvisor(
                extracurricular_id=activity.id, teacher_id=teacher.id
            )
        )
        db.add(
            ScheduleEvent(
                event_type=ScheduleEventType.KBM,
                title="Matematika",
                academic_year_id=data["year"].id,
                rombel_id=data["rombel"].id,
                subject_id=data["subject"].id,
                teacher_id=teacher.id,
                day_of_week=monday,
                start_time=time(15, 0),
                end_time=time(16, 0),
            )
        )
        db.commit()
        _as_user(client, admin)
        conflict = client.post(
            "/api/v1/extracurriculars/schedules",
            json={
                "extracurricular_id": str(activity.id),
                "day_of_week": monday,
                "start_time": "15:30:00",
                "end_time": "16:30:00",
            },
        )
        assert conflict.status_code == 409
        assert "mapel" in conflict.json()["detail"]

        available = client.post(
            "/api/v1/extracurriculars/schedules",
            json={
                "extracurricular_id": str(activity.id),
                "day_of_week": monday,
                "start_time": "16:00:00",
                "end_time": "17:00:00",
            },
        )
        assert available.status_code == 201, available.text

        # Menambah pembina yang jam mengajarnya bertabrakan juga ditolak.
        other_activity = Extracurricular(
            academic_year=data["year"], name=f"Ekskul Lain {uuid4().hex[:4]}"
        )
        db.add(other_activity)
        db.commit()
        slot = db.get(ExtracurricularSchedule, UUID(available.json()["id"]))
        other_slot = ExtracurricularSchedule(
            extracurricular_id=other_activity.id,
            day_of_week=slot.day_of_week,
            start_time=slot.start_time,
            end_time=slot.end_time,
        )
        db.add(other_slot)
        db.commit()
        blocked_advisor = client.post(
            f"/api/v1/extracurriculars/{other_activity.id}/advisors",
            json={"teacher_id": str(teacher.id)},
        )
        assert blocked_advisor.status_code == 409

        # Akses mapel juga ditolak oleh dependensi peran, bukan hanya UI.
        _as_user(client, data["guru"])
        assert client.get("/api/v1/attendance/daily").status_code == 403
    finally:
        app.dependency_overrides.clear()
        db.close()


def test_mapel_teacher_can_also_be_advisor_and_new_ekskul_account_is_supported():
    client, db = _client()
    data = _school(db)
    try:
        _as_user(client, data["admin"])
        assigned = client.post(
            f"/api/v1/extracurriculars/{data['activity'].id}/advisors",
            json={"teacher_id": str(data["other_teacher"].id)},
        )
        assert assigned.status_code == 201, assigned.text

        _as_user(client, data["other_guru"])
        mine = client.get("/api/v1/extracurriculars/mine")
        assert mine.status_code == 200
        assert [item["id"] for item in mine.json()] == [str(data["activity"].id)]
        assert client.get(
            f"/api/v1/extracurriculars/{data['activity'].id}/grades",
            params={"semester": "GANJIL"},
        ).status_code == 200

        _as_user(client, data["admin"])
        username = f"guru-baru-{uuid4().hex[:6]}"
        created_user = client.post(
            "/api/v1/management/users",
            json={
                "username": username,
                "password": "rahasia123",
                "full_name": "Guru Ekskul Baru",
                "role": "GURU_EKSKUL",
            },
        )
        assert created_user.status_code == 201, created_user.text
        assert created_user.json()["role"] == "GURU_EKSKUL"
        created_teacher = client.post(
            "/api/v1/management/teachers",
            json={
                "user_id": created_user.json()["id"],
                "nip": f"NIP-BARU-{uuid4().hex[:6]}",
                "is_active": True,
            },
        )
        assert created_teacher.status_code == 201, created_teacher.text
    finally:
        app.dependency_overrides.clear()
        db.close()


def test_adviser_can_manage_participants_with_scoped_candidates():
    client, db = _client()
    data = _school(db)
    activity = data["activity"]
    students = data["students"]
    try:
        students[2].is_active = False
        other_year_activity = Extracurricular(
            academic_year=data["year"], name=f"Ekskul Lain {uuid4().hex[:5]}"
        )
        unassigned_user = User(
            username=f"ekskul-lain-{uuid4().hex[:6]}",
            hashed_password="unused",
            full_name="Pembina Kegiatan Lain",
            role=Role.GURU_EKSKUL,
        )
        unassigned_teacher = Teacher(user=unassigned_user, nip=f"NIP-{uuid4().hex[:6]}")
        db.add_all([other_year_activity, unassigned_user, unassigned_teacher])
        db.flush()
        db.add(
            ExtracurricularAdvisor(
                extracurricular_id=other_year_activity.id,
                teacher_id=unassigned_teacher.id,
            )
        )
        db.commit()

        _as_user(client, data["admin"])
        for teacher_id in (data["teacher"].id, data["other_teacher"].id):
            response = client.post(
                f"/api/v1/extracurriculars/{activity.id}/advisors",
                json={"teacher_id": str(teacher_id)},
            )
            assert response.status_code == 201, response.text

        _as_user(client, data["guru"])
        initial = client.get(f"/api/v1/extracurriculars/{activity.id}/participants")
        assert initial.status_code == 200
        assert initial.json() == []

        candidates = client.get(
            f"/api/v1/extracurriculars/{activity.id}/student-candidates",
            params={"limit": 100},
        )
        assert candidates.status_code == 200
        candidate_ids = {item["student_id"] for item in candidates.json()}
        assert candidate_ids == {str(students[0].id), str(students[1].id)}
        assert all("rombel_name" in item for item in candidates.json())
        searched = client.get(
            f"/api/v1/extracurriculars/{activity.id}/student-candidates",
            params={"q": "Siswa Dua"},
        )
        assert [item["student_id"] for item in searched.json()] == [str(students[1].id)]

        added = client.post(
            f"/api/v1/extracurriculars/{activity.id}/participants",
            json={"student_ids": [str(students[0].id)]},
        )
        assert added.status_code == 201, added.text
        assert [item["student_id"] for item in added.json()] == [str(students[0].id)]

        after_add = client.get(
            f"/api/v1/extracurriculars/{activity.id}/student-candidates"
        )
        assert [item["student_id"] for item in after_add.json()] == [
            str(students[1].id)
        ]

        inactive_rejected = client.post(
            f"/api/v1/extracurriculars/{activity.id}/participants",
            json={"student_ids": [str(students[2].id)]},
        )
        assert inactive_rejected.status_code == 422

        removed = client.delete(
            f"/api/v1/extracurriculars/{activity.id}/participants/{students[0].id}"
        )
        assert removed.status_code == 204
        after_remove = client.get(
            f"/api/v1/extracurriculars/{activity.id}/participants"
        ).json()
        assert len(after_remove) == 1
        assert after_remove[0]["is_active"] is False
        # Peserta yang dinonaktifkan tetap bukan kandidat; aktifkan dari daftar.
        assert client.get(
            f"/api/v1/extracurriculars/{activity.id}/student-candidates"
        ).json()[0]["student_id"] == str(students[1].id)

        reactivated = client.post(
            f"/api/v1/extracurriculars/{activity.id}/participants",
            json={"student_ids": [str(students[0].id)]},
        )
        assert reactivated.status_code == 201, reactivated.text

        # Guru mapel yang ditunjuk sebagai pembina mendapat akses yang sama.
        _as_user(client, data["other_guru"])
        assert client.get(
            f"/api/v1/extracurriculars/{activity.id}/participants"
        ).status_code == 200
        assert client.post(
            f"/api/v1/extracurriculars/{activity.id}/participants",
            json={"student_ids": [str(students[1].id)]},
        ).status_code == 201

        _as_user(client, unassigned_user)
        assert client.get(
            f"/api/v1/extracurriculars/{activity.id}/participants"
        ).status_code == 403
        assert client.get(
            f"/api/v1/extracurriculars/{activity.id}/student-candidates"
        ).status_code == 403
        assert client.post(
            f"/api/v1/extracurriculars/{activity.id}/participants",
            json={"student_ids": [str(students[1].id)]},
        ).status_code == 403

        _as_user(client, data["admin"])
        assert client.get(
            f"/api/v1/extracurriculars/{activity.id}/participants"
        ).status_code == 200
    finally:
        app.dependency_overrides.clear()
        db.close()


def test_rapor_draft_syncs_followed_activities_and_teacher_grades():
    client, db = _client()
    data = _school(db)
    activity = data["activity"]
    students = data["students"]
    try:
        _as_user(client, data["admin"])
        assert client.post(
            f"/api/v1/extracurriculars/{activity.id}/advisors",
            json={"teacher_id": str(data["teacher"].id)},
        ).status_code == 201
        assert client.post(
            f"/api/v1/extracurriculars/{activity.id}/participants",
            json={"student_ids": [str(students[0].id), str(students[1].id)]},
        ).status_code == 201
        non_followed = Extracurricular(
            academic_year=data["year"], name=f"Ekskul Tidak Diikuti {uuid4().hex[:4]}"
        )
        db.add(non_followed)
        db.commit()

        created = client.put(
            f"/api/v1/erapor/cards/{students[0].id}",
            params={
                "academic_year_id": str(data["year"].id),
                "semester": "GANJIL",
            },
            json={
                "rombel_id": str(data["rombel"].id),
                "subjects": [
                    {"subject_id": str(data["subject"].id), "final_score": 80}
                ],
            },
        )
        assert created.status_code == 200, created.text
        assert [row["name"] for row in created.json()["extracurriculars"]] == [
            activity.name
        ]

        _as_user(client, data["guru"])
        saved = client.put(
            f"/api/v1/extracurriculars/{activity.id}/grades",
            params={"semester": "GANJIL"},
            json={
                "items": [
                    {
                        "student_id": str(students[0].id),
                        "score": "A",
                        "description": "Aktif",
                    },
                    {"student_id": str(students[1].id), "score": "B"},
                ]
            },
        )
        assert saved.status_code == 200, saved.text

        _as_user(client, data["admin"])
        draft = client.get(
            f"/api/v1/erapor/cards/{students[0].id}",
            params={
                "academic_year_id": str(data["year"].id),
                "semester": "GANJIL",
            },
        )
        assert draft.status_code == 200
        extras = draft.json()["extracurriculars"]
        assert [(row["name"], row["score"]) for row in extras] == [
            (activity.name, "A")
        ]
        assert extras[0]["from_teacher"] is True
        assert extras[0]["description"] == "Aktif"

        # Nilai yang baru diinput guru dipakai saat rapor dibuka kembali.
        _as_user(client, data["guru"])
        assert client.put(
            f"/api/v1/extracurriculars/{activity.id}/grades",
            params={"semester": "GANJIL"},
            json={
                "items": [
                    {"student_id": str(students[0].id), "score": "C"}
                ]
            },
        ).status_code == 200

        _as_user(client, data["admin"])
        refreshed = client.get(
            f"/api/v1/erapor/cards/{students[0].id}",
            params={
                "academic_year_id": str(data["year"].id),
                "semester": "GANJIL",
            },
        )
        assert refreshed.json()["extracurriculars"][0]["score"] == "C"

        finalized = client.post(
            f"/api/v1/erapor/cards/{students[0].id}/finalize",
            params={
                "academic_year_id": str(data["year"].id),
                "semester": "GANJIL",
            },
        )
        assert finalized.status_code == 200, finalized.text
        final_extras = finalized.json()["extracurriculars"]
        assert [(row["name"], row["score"]) for row in final_extras] == [
            (activity.name, "C")
        ]

        # Sebelum rapor siswa kedua dibuat, daftar kegiatan dan nilainya sudah
        # dapat ditampilkan untuk mengisi editor rapor.
        plan = client.get(
            f"/api/v1/erapor/cards/{students[1].id}/extracurriculars",
            params={
                "academic_year_id": str(data["year"].id),
                "semester": "GANJIL",
            },
        )
        assert plan.status_code == 200
        assert [(row["name"], row["score"]) for row in plan.json()] == [
            (activity.name, "B")
        ]
        assert plan.json()[0]["from_teacher"] is True
        assert non_followed.name not in {row["name"] for row in plan.json()}
    finally:
        app.dependency_overrides.clear()
        db.close()
