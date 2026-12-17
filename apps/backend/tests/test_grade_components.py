from datetime import datetime, timezone
from decimal import Decimal

from app.models import (
    AcademicTerm,
    AssessmentComponent,
    AssessmentScheme,
    AttendanceSession,
    AttendanceStatus,
    DailyAttendance,
    ReportCard,
    ReportCardSubject,
    ReportStatus,
    SessionDailyGrade,
    Semester,
)
from app.services.assessment_grading import (
    attendance_score,
    calculate_grade,
)
from app.services.attendance_records import local_today


def test_session_material_and_daily_grades_are_editable_while_open(face_app):
    env = face_app.build_school()
    client = face_app.as_user(env["admin"])
    session_id = env["session"].id

    updated = client.put(
        f"/api/v1/attendance/daily/sessions/{session_id}/material",
        json={"material": "Persamaan linear dan latihan soal"},
    )
    assert updated.status_code == 200
    assert updated.json()["material"] == "Persamaan linear dan latihan soal"

    grades = client.get(f"/api/v1/attendance/daily/sessions/{session_id}/grades")
    assert grades.status_code == 200
    assert grades.json()["can_edit"] is True
    assert len(grades.json()["students"]) == 2

    saved = client.put(
        f"/api/v1/attendance/daily/sessions/{session_id}/grades",
        json={
            "entries": [
                {
                    "student_id": str(env["student"].id),
                    "knowledge_score": 0,
                    "skills_score": 88.5,
                },
                {
                    "student_id": str(env["other_student"].id),
                    "knowledge_score": None,
                    "skills_score": None,
                },
            ]
        },
    )
    assert saved.status_code == 200
    student_rows = {row["student_id"]: row for row in saved.json()["students"]}
    assert student_rows[str(env["student"].id)]["knowledge_score"] == 0
    assert student_rows[str(env["other_student"].id)]["knowledge_score"] is None

    client.post(f"/api/v1/attendance/daily/sessions/{session_id}/close")
    closed = client.put(
        f"/api/v1/attendance/daily/sessions/{session_id}/grades",
        json={"entries": []},
    )
    assert closed.status_code == 409
    closed_material = client.put(
        f"/api/v1/attendance/daily/sessions/{session_id}/material",
        json={"material": "Diubah setelah tutup"},
    )
    assert closed_material.status_code == 409

    client.post(
        "/api/v1/attendance/daily/sessions/open",
        json={"schedule_event_id": str(env["schedule"].id)},
    )
    reopened = client.put(
        f"/api/v1/attendance/daily/sessions/{session_id}/material",
        json={"material": "Materi setelah dibuka kembali"},
    )
    assert reopened.status_code == 200


def test_terms_and_scheme_are_versioned_and_scheme_blocks_manual_final_scores(face_app):
    env = face_app.build_school()
    client = face_app.as_user(env["admin"])
    today = local_today()
    term_res = client.put(
        "/api/v1/erapor/terms",
        json={
            "academic_year_id": str(env["year"].id),
            "semester": "GANJIL",
            "start_date": today.isoformat(),
            "end_date": today.isoformat(),
        },
    )
    assert term_res.status_code == 200, term_res.text
    term_id = term_res.json()["id"]

    payload = {
        "term_id": term_id,
        "include_daily": True,
        "daily_weight": 30,
        "include_mid": True,
        "mid_weight": 20,
        "include_exam": True,
        "exam_weight": 40,
        "include_attendance": True,
        "attendance_weight": 10,
    }
    first = client.post("/api/v1/erapor/assessment-schemes", json=payload)
    assert first.status_code == 200, first.text
    assert first.json()["version"] == 1
    second = client.post("/api/v1/erapor/assessment-schemes", json=payload)
    assert second.status_code == 200, second.text
    assert second.json()["version"] == 2

    listing = client.get(
        "/api/v1/erapor/assessment-schemes", params={"term_id": term_id}
    )
    assert listing.status_code == 200
    assert listing.json()["active"]["version"] == 2
    assert len(listing.json()["versions"]) == 2

    preview = client.post(
        "/api/v1/erapor/assessment-schemes/preview", json=payload
    )
    assert preview.status_code == 200, preview.text
    assert sum(preview.json()["normalized_weights"].values()) == 100.0
    assert preview.json()["draft_card_count"] == 0

    manual = client.put(
        "/api/v1/erapor/grades",
        json={
            "academic_year_id": str(env["year"].id),
            "semester": "GANJIL",
            "rombel_id": str(env["rombel"].id),
            "subject_id": str(env["subject"].id),
            "entries": [
                {
                    "student_id": str(env["student"].id),
                    "knowledge_score": 80,
                    "skills_score": 80,
                }
            ],
        },
    )
    assert manual.status_code == 409


def test_attendance_score_and_missing_components_do_not_renormalize():
    score, total = attendance_score(
        {"HADIR": 8, "TERLAMBAT": 1, "IZIN": 1, "SAKIT": 0, "ALPA": 1}
    )
    assert total == 11
    assert score == 86.36
    assert attendance_score(None) == (None, 0)


def test_exam_grades_endpoint_roundtrip(face_app):
    env = face_app.build_school()
    client = face_app.as_user(env["admin"])
    today = local_today()
    term = AcademicTerm(
        academic_year_id=env["year"].id,
        semester=Semester.GANJIL,
        start_date=today,
        end_date=today,
        created_by=env["admin"].id,
        updated_by=env["admin"].id,
    )
    face_app.session.add(term)
    face_app.session.commit()
    response = client.put(
        "/api/v1/erapor/exam-grades",
        params={
            "term_id": str(term.id),
            "rombel_id": str(env["rombel"].id),
            "subject_id": str(env["subject"].id),
            "component": AssessmentComponent.MID_SEMESTER.value,
        },
        json={
            "entries": [
                {
                    "student_id": str(env["student"].id),
                    "knowledge_score": 75,
                    "skills_score": 80,
                },
                {
                    "student_id": str(env["other_student"].id),
                    "knowledge_score": None,
                    "skills_score": None,
                },
            ]
        },
    )
    assert response.status_code == 200, response.text
    matrix = client.get(
        "/api/v1/erapor/exam-grades",
        params={
            "term_id": str(term.id),
            "rombel_id": str(env["rombel"].id),
            "subject_id": str(env["subject"].id),
            "component": AssessmentComponent.MID_SEMESTER.value,
        },
    )
    assert matrix.status_code == 200
    rows = {row["student_id"]: row for row in matrix.json()["students"]}
    assert rows[str(env["student"].id)]["knowledge_score"] == 75
    assert rows[str(env["other_student"].id)]["knowledge_score"] is None


def test_composition_is_not_renormalized_and_dashboard_uses_it(face_app):
    env = face_app.build_school()
    client = face_app.as_user(env["admin"])
    today = local_today()
    db = face_app.session
    term = AcademicTerm(
        academic_year_id=env["year"].id,
        semester=Semester.GANJIL,
        start_date=today,
        end_date=today,
        created_by=env["admin"].id,
        updated_by=env["admin"].id,
    )
    db.add(term)
    db.flush()
    db.add(
        AssessmentScheme(
            term_id=term.id,
            version=1,
            is_active=True,
            include_daily=True,
            daily_weight=30,
            include_mid=True,
            mid_weight=20,
            include_exam=True,
            exam_weight=40,
            include_attendance=True,
            attendance_weight=10,
        )
    )
    db.add_all(
        [
            SessionDailyGrade(
                session_id=env["session"].id,
                student_id=env["student"].id,
                knowledge_score=80,
                skills_score=90,
            ),
            DailyAttendance(
                student_id=env["student"].id,
                schedule_event_id=env["schedule"].id,
                date=today,
                status=AttendanceStatus.HADIR,
            ),
            __import__("app.models", fromlist=["AssessmentScore"]).AssessmentScore(
                term_id=term.id,
                subject_id=env["subject"].id,
                student_id=env["student"].id,
                component="MID_SEMESTER",
                knowledge_score=70,
                skills_score=80,
            ),
            __import__("app.models", fromlist=["AssessmentScore"]).AssessmentScore(
                term_id=term.id,
                subject_id=env["subject"].id,
                student_id=env["student"].id,
                component="SEMESTER",
                knowledge_score=90,
                skills_score=100,
            ),
        ]
    )
    db.commit()

    matrix = client.get(
        "/api/v1/erapor/grades",
        params={
            "academic_year_id": str(env["year"].id),
            "semester": "GANJIL",
            "rombel_id": str(env["rombel"].id),
            "subject_id": str(env["subject"].id),
        },
    )
    assert matrix.status_code == 200, matrix.text
    body = matrix.json()
    assert body["formula_active"] is True
    rows = {row["student_id"]: row for row in body["students"]}
    complete = rows[str(env["student"].id)]
    assert complete["knowledge_score"] == 82.22
    assert complete["skills_score"] == 92.22
    assert complete["final_score"] == 88.5
    incomplete = rows[str(env["other_student"].id)]
    assert incomplete["final_score"] is None
    assert incomplete["missing_sources"]

    from app.models import AssessmentScore
    from app.services.report_cards import ensure_card, finalize_card

    card, _ = ensure_card(
        db,
        student=env["student"],
        rombel=env["rombel"],
        academic_year=env["year"],
        semester=Semester.GANJIL,
        actor=env["admin"],
    )
    finalize_card(db, card, env["admin"])
    db.commit()
    db.refresh(card)
    row = next(item for item in card.subjects if item.subject_id == env["subject"].id)
    assert row.final_score == Decimal("88.50")
    assert row.assessment_scheme_id is not None
    assert row.grade_breakdown["final"] == 88.5

    # Final snapshots cannot be rewritten by changing the active scheme.
    scheme = db.query(AssessmentScheme).one()
    scheme.attendance_weight = 0
    scheme.include_attendance = False
    db.commit()
    client.get(
        "/api/v1/erapor/cards/" + str(env["student"].id),
        params={
            "academic_year_id": str(env["year"].id),
            "semester": "GANJIL",
        },
    )
    db.refresh(row)
    assert row.final_score == Decimal("88.50")

    dashboard = client.get(
        "/api/v1/erapor/dashboard/academic",
        params={"term_id": str(term.id)},
    )
    assert dashboard.status_code == 200, dashboard.text
    dash = dashboard.json()
    assert dash["formula_active"] is True
    student_row = next(
        item for item in dash["students"] if item["student_id"] == str(env["student"].id)
    )
    assert student_row["assessed_subjects"] == 1
    assert student_row["average_knowledge"] == 82.22
    assert student_row["average_skills"] == 92.22
    attendance_row = next(
        item for item in dash["attendance"] if item["student_id"] == str(env["student"].id)
    )
    assert attendance_row["recorded_sessions"] == 1


def test_finalization_needs_complete_components_then_locks_inputs(face_app):
    from fastapi import HTTPException
    import pytest
    from app.models import AssessmentScore, DailyAttendance, ReportStatus
    from app.services.report_cards import ensure_card, finalize_card

    env = face_app.build_school()
    client = face_app.as_user(env["admin"])
    db = face_app.session
    today = local_today()
    term = AcademicTerm(
        academic_year_id=env["year"].id,
        semester=Semester.GANJIL,
        start_date=today,
        end_date=today,
        created_by=env["admin"].id,
        updated_by=env["admin"].id,
    )
    db.add(term)
    db.flush()
    db.add(
        AssessmentScheme(
            term_id=term.id,
            version=1,
            is_active=True,
            include_daily=True,
            daily_weight=30,
            include_mid=True,
            mid_weight=20,
            include_exam=True,
            exam_weight=40,
            include_attendance=True,
            attendance_weight=10,
        )
    )
    db.add_all(
        [
            SessionDailyGrade(
                session_id=env["session"].id,
                student_id=env["student"].id,
                knowledge_score=80,
                skills_score=80,
            ),
            AssessmentScore(
                term_id=term.id,
                subject_id=env["subject"].id,
                student_id=env["student"].id,
                component="MID_SEMESTER",
                knowledge_score=70,
                skills_score=70,
            ),
            AssessmentScore(
                term_id=term.id,
                subject_id=env["subject"].id,
                student_id=env["student"].id,
                component="SEMESTER",
                knowledge_score=90,
                skills_score=90,
            ),
        ]
    )
    db.commit()
    card, _ = ensure_card(
        db,
        student=env["student"],
        rombel=env["rombel"],
        academic_year=env["year"],
        semester=Semester.GANJIL,
        actor=env["admin"],
    )
    db.commit()
    with pytest.raises(HTTPException) as exc:
        finalize_card(db, card, env["admin"])
    assert "Nilai akhir belum lengkap" in exc.value.detail
    db.rollback()

    card = db.query(ReportCard).filter(ReportCard.student_id == env["student"].id).one()
    db.add(
        DailyAttendance(
            student_id=env["student"].id,
            schedule_event_id=env["schedule"].id,
            date=today,
            status=AttendanceStatus.HADIR,
        )
    )
    db.commit()
    finalize_card(db, card, env["admin"])
    db.commit()
    db.refresh(card)
    assert card.status == ReportStatus.FINAL

    blocked = client.put(
        "/api/v1/erapor/exam-grades",
        params={
            "term_id": str(term.id),
            "rombel_id": str(env["rombel"].id),
            "subject_id": str(env["subject"].id),
            "component": "SEMESTER",
        },
        json={
            "entries": [
                {
                    "student_id": str(env["student"].id),
                    "knowledge_score": 99,
                    "skills_score": 99,
                }
            ]
        },
    )
    assert blocked.status_code == 409


def test_daily_grade_access_and_final_lock(face_app):
    env = face_app.build_school()
    db = face_app.session
    today = local_today()
    term = AcademicTerm(
        academic_year_id=env["year"].id,
        semester=Semester.GANJIL,
        start_date=today,
        end_date=today,
        created_by=env["admin"].id,
        updated_by=env["admin"].id,
    )
    db.add(term)
    db.flush()
    db.add(
        ReportCard(
            academic_year_id=env["year"].id,
            semester=Semester.GANJIL,
            student_id=env["student"].id,
            rombel_id=env["rombel"].id,
            student_name=env["student"].full_name,
            rombel_name=env["rombel"].name,
            status=ReportStatus.FINAL,
            created_by=env["admin"].id,
            updated_by=env["admin"].id,
        )
    )
    db.add(
        SessionDailyGrade(
            session_id=env["session"].id,
            student_id=env["student"].id,
            knowledge_score=80,
            skills_score=80,
        )
    )
    db.commit()
    blocked = face_app.as_user(env["admin"]).put(
        f"/api/v1/attendance/daily/sessions/{env['session'].id}/grades",
        json={
            "entries": [
                {
                    "student_id": str(env["student"].id),
                    "knowledge_score": 81,
                    "skills_score": 80,
                }
            ]
        },
    )
    assert blocked.status_code == 409

    other = face_app.as_user(env["other_teacher_user"])
    forbidden = other.put(
        f"/api/v1/attendance/daily/sessions/{env['session'].id}/material",
        json={"material": "Tidak boleh"},
    )
    assert forbidden.status_code == 403
    assert other.get(
        f"/api/v1/attendance/daily/sessions/{env['session'].id}/grades"
    ).status_code == 403


def test_overlapping_semester_dates_are_rejected(face_app):
    env = face_app.build_school()
    client = face_app.as_user(env["admin"])
    first = client.put(
        "/api/v1/erapor/terms",
        json={
            "academic_year_id": str(env["year"].id),
            "semester": "GANJIL",
            "start_date": "2027-01-01",
            "end_date": "2027-06-30",
        },
    )
    assert first.status_code == 200
    second = client.put(
        "/api/v1/erapor/terms",
        json={
            "academic_year_id": str(env["year"].id),
            "semester": "GENAP",
            "start_date": "2027-06-01",
            "end_date": "2027-12-31",
        },
    )
    assert second.status_code == 409


def test_dashboard_reports_uas_completion_and_attendance_patterns(face_app):
    from datetime import timedelta, time
    from app.models import AcademicTerm, AssessmentScheme, AssessmentScore, DailyAttendance, ScheduleEvent, ScheduleEventType

    env = face_app.build_school()
    client = face_app.as_user(env["admin"])
    db = face_app.session
    today = local_today()
    term = AcademicTerm(
        academic_year_id=env["year"].id,
        semester=Semester.GANJIL,
        start_date=today - timedelta(days=3),
        end_date=today,
        created_by=env["admin"].id,
        updated_by=env["admin"].id,
    )
    db.add(term)
    db.flush()
    db.add(
        AssessmentScheme(
            term_id=term.id,
            version=1,
            is_active=True,
            include_daily=False,
            daily_weight=0,
            include_mid=False,
            mid_weight=0,
            include_exam=True,
            exam_weight=100,
            include_attendance=False,
            attendance_weight=0,
            good_threshold=85,
            attention_threshold=75,
            alpha_threshold=1,
            late_threshold=1,
            truancy_threshold=1,
        )
    )
    second_schedule = ScheduleEvent(
        event_type=ScheduleEventType.KBM,
        title="KBM kedua untuk bolos",
        academic_year_id=env["year"].id,
        rombel_id=env["rombel"].id,
        subject_id=env["subject"].id,
        teacher_id=env["teacher"].id,
        day_of_week=today.weekday(),
        start_time=time(9, 0),
        end_time=time(10, 0),
    )
    db.add(second_schedule)
    db.flush()
    db.add_all(
        [
            AssessmentScore(
                term_id=term.id,
                subject_id=env["subject"].id,
                student_id=env["student"].id,
                component="SEMESTER",
                knowledge_score=90,
                skills_score=95,
            ),
        ]
    )
    db.flush()
    db.add_all(
        [
            DailyAttendance(
                student_id=env["student"].id,
                schedule_event_id=env["schedule"].id,
                date=today,
                status=AttendanceStatus.HADIR,
            ),
            DailyAttendance(
                student_id=env["student"].id,
                schedule_event_id=second_schedule.id,
                date=today,
                status=AttendanceStatus.ALPA,
            ),
            DailyAttendance(
                student_id=env["student"].id,
                schedule_event_id=env["schedule"].id,
                date=today - timedelta(days=1),
                status=AttendanceStatus.ALPA,
            ),
            DailyAttendance(
                student_id=env["student"].id,
                schedule_event_id=env["schedule"].id,
                date=today - timedelta(days=2),
                status=AttendanceStatus.TERLAMBAT,
            ),
        ]
    )
    db.commit()

    response = client.get(
        "/api/v1/erapor/dashboard/academic",
        params={"term_id": term.id},
    )
    assert response.status_code == 200, response.text
    data = response.json()
    summary = data["uas_summary"][0]
    assert summary["student_count"] == 2
    assert summary["entered_count"] == 1
    assert summary["average_knowledge"] == 90
    assert summary["average_skills"] == 95
    student_row = next(
        row for row in data["students"] if row["student_id"] == str(env["student"].id)
    )
    assert student_row["assessed_subjects"] == 1
    assert student_row["is_good"] is True
    attendance = next(
        row for row in data["attendance"] if row["student_id"] == str(env["student"].id)
    )
    assert attendance["alpha_days"] == 1
    assert attendance["truancy_days"] == 1
    assert attendance["late_sessions"] == 1
    assert attendance["needs_attention"] is True


def test_composition_preserves_legacy_manual_values_in_breakdown(face_app):
    from app.models import ReportCardSubject
    from app.services.assessment_grading import sync_card_for_active_scheme
    from app.services.report_cards import ensure_card

    env = face_app.build_school()
    db = face_app.session
    today = local_today()
    term = AcademicTerm(
        academic_year_id=env["year"].id,
        semester=Semester.GANJIL,
        start_date=today,
        end_date=today,
        created_by=env["admin"].id,
        updated_by=env["admin"].id,
    )
    db.add(term)
    db.flush()
    scheme = AssessmentScheme(
        term_id=term.id,
        version=1,
        is_active=True,
        include_daily=False,
        daily_weight=0,
        include_mid=False,
        mid_weight=0,
        include_exam=True,
        exam_weight=100,
        include_attendance=False,
        attendance_weight=0,
    )
    db.add(scheme)
    card, _ = ensure_card(
        db,
        student=env["student"],
        rombel=env["rombel"],
        academic_year=env["year"],
        semester=Semester.GANJIL,
        actor=env["admin"],
    )
    card.subjects.append(
        ReportCardSubject(
            subject_id=env["subject"].id,
            subject_name=env["subject"].name,
            category="WAJIB",
            knowledge_score=77,
            skills_score=88,
            final_score=82.5,
            predicate="B",
            description="Nilai manual sebelum komposisi aktif",
        )
    )
    db.commit()
    sync_card_for_active_scheme(db, card, env["admin"])
    db.flush()
    row = next(item for item in card.subjects if item.subject_id == env["subject"].id)
    assert row.grade_breakdown["legacy_manual"]["knowledge"] == 77
    assert row.grade_breakdown["legacy_manual"]["final"] == 82.5
    assert not row.grade_breakdown["complete"]
    row_updated = row.updated_at
    card_updated = card.updated_at

    # A second no-op sync must not make the report look freshly edited.
    sync_card_for_active_scheme(db, card, env["admin"])
    db.flush()
    assert row.updated_at == row_updated
    assert card.updated_at == card_updated
    assert "legacy_manual" in row.grade_breakdown
