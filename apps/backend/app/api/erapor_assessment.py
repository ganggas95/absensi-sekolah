"""Assessment periods, source composition, and Mid/UAS component input."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, selectinload

from app.db import get_db
from app.deps import require_admin, require_admin_or_guru
from app.models import (
    AcademicTerm,
    AcademicYear,
    AssessmentComponent,
    AssessmentScheme,
    AssessmentScore,
    AttendanceStatus,
    DailyAttendance,
    ReportCard,
    ReportCardSubject,
    ReportStatus,
    Role,
    Rombel,
    ScheduleEvent,
    ScheduleEventType,
    Semester,
    Student,
    Subject,
    User,
)
from app.schemas import (
    AcademicTermOut,
    AcademicTermUpsert,
    AssessmentSchemeCreate,
    AssessmentSchemeListOut,
    AssessmentSchemeOut,
    AssessmentSchemePreviewOut,
    ExamGradeBatch,
    ExamGradeMatrixOut,
    ExamGradeSaved,
    ExamGradeStudent,
    AcademicDashboardOut,
    StudentAchievementRow,
    StudentAttendanceRiskRow,
    UASSummaryRow,
)
from app.services.assessment_grading import (
    active_scheme,
    calculate_for_student_subject,
    load_component_context,
    normalized_weights,
)
from app.services.erapor_access import (
    require_subject_access,
    resolve_erapor_scope,
)

router = APIRouter(prefix="/api/v1/erapor")


def _term_or_404(db: Session, term_id: UUID) -> AcademicTerm:
    term = db.get(AcademicTerm, term_id)
    if term is None:
        raise HTTPException(status_code=404, detail="Periode semester tidak ditemukan")
    return term


def _term_out(db: Session, term: AcademicTerm) -> AcademicTermOut:
    year = db.get(AcademicYear, term.academic_year_id)
    scheme = active_scheme(db, term)
    return AcademicTermOut(
        id=term.id,
        academic_year_id=term.academic_year_id,
        academic_year_name=year.year_name if year else "",
        semester=term.semester,
        start_date=term.start_date,
        end_date=term.end_date,
        active_scheme_version=scheme.version if scheme else None,
        active_scheme_id=scheme.id if scheme else None,
    )


def _scheme_out(db: Session, scheme: AssessmentScheme) -> AssessmentSchemeOut:
    actor = db.get(User, scheme.created_by) if scheme.created_by else None
    return AssessmentSchemeOut(
        id=scheme.id,
        term_id=scheme.term_id,
        version=scheme.version,
        is_active=scheme.is_active,
        include_daily=scheme.include_daily,
        daily_weight=scheme.daily_weight,
        include_mid=scheme.include_mid,
        mid_weight=scheme.mid_weight,
        include_exam=scheme.include_exam,
        exam_weight=scheme.exam_weight,
        include_attendance=scheme.include_attendance,
        attendance_weight=scheme.attendance_weight,
        good_threshold=float(scheme.good_threshold),
        attention_threshold=float(scheme.attention_threshold),
        alpha_threshold=scheme.alpha_threshold,
        late_threshold=scheme.late_threshold,
        truancy_threshold=scheme.truancy_threshold,
        created_by_name=actor.full_name if actor else None,
        created_at=scheme.created_at,
    )


def _validate_term_dates(db: Session, payload: AcademicTermUpsert, current_id: UUID | None = None) -> None:
    overlapping = (
        db.query(AcademicTerm)
        .filter(
            AcademicTerm.start_date <= payload.end_date,
            AcademicTerm.end_date >= payload.start_date,
        )
        .all()
    )
    if any(term.id != current_id for term in overlapping):
        raise HTTPException(
            status_code=409,
            detail="Periode semester bertumpang tindih dengan periode lain",
        )


@router.get("/terms", response_model=list[AcademicTermOut])
def list_terms(
    academic_year_id: UUID | None = Query(None),
    _: User = Depends(require_admin_or_guru),
    db: Session = Depends(get_db),
):
    query = db.query(AcademicTerm)
    if academic_year_id:
        query = query.filter(AcademicTerm.academic_year_id == academic_year_id)
    terms = query.order_by(AcademicTerm.start_date.desc()).all()
    return [_term_out(db, term) for term in terms]


@router.put("/terms", response_model=AcademicTermOut)
def upsert_term(
    payload: AcademicTermUpsert,
    current: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    year = db.get(AcademicYear, payload.academic_year_id)
    if year is None:
        raise HTTPException(status_code=404, detail="Tahun ajaran tidak ditemukan")
    existing = (
        db.query(AcademicTerm)
        .filter(
            AcademicTerm.academic_year_id == payload.academic_year_id,
            AcademicTerm.semester == payload.semester,
        )
        .one_or_none()
    )
    _validate_term_dates(db, payload, existing.id if existing else None)
    now = datetime.now(timezone.utc)
    if existing is None:
        term = AcademicTerm(
            academic_year_id=payload.academic_year_id,
            semester=payload.semester,
            start_date=payload.start_date,
            end_date=payload.end_date,
            created_by=current.id,
            updated_by=current.id,
            created_at=now,
            updated_at=now,
        )
        db.add(term)
    else:
        term = existing
        term.start_date = payload.start_date
        term.end_date = payload.end_date
        term.updated_by = current.id
        term.updated_at = now
    db.commit()
    db.refresh(term)
    return _term_out(db, term)


@router.get("/assessment-schemes", response_model=AssessmentSchemeListOut)
def get_assessment_schemes(
    term_id: UUID,
    _: User = Depends(require_admin_or_guru),
    db: Session = Depends(get_db),
):
    term = _term_or_404(db, term_id)
    versions = (
        db.query(AssessmentScheme)
        .filter(AssessmentScheme.term_id == term_id)
        .order_by(AssessmentScheme.version.desc())
        .all()
    )
    active = next((item for item in versions if item.is_active), None)
    return AssessmentSchemeListOut(
        term=_term_out(db, term),
        active=_scheme_out(db, active) if active else None,
        versions=[_scheme_out(db, item) for item in versions],
    )


@router.post("/assessment-schemes/preview", response_model=AssessmentSchemePreviewOut)
def preview_assessment_scheme(
    payload: AssessmentSchemeCreate,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    from app.services.report_cards import get_expected_subjects

    term = _term_or_404(db, payload.term_id)
    versions = (
        db.query(AssessmentScheme.version)
        .filter(AssessmentScheme.term_id == term.id)
        .all()
    )
    next_version = (max((row[0] for row in versions), default=0) or 0) + 1
    proposal = AssessmentScheme(
        id=uuid4(),
        term_id=term.id,
        version=next_version,
        is_active=True,
        include_daily=payload.include_daily,
        daily_weight=payload.daily_weight,
        include_mid=payload.include_mid,
        mid_weight=payload.mid_weight,
        include_exam=payload.include_exam,
        exam_weight=payload.exam_weight,
        include_attendance=payload.include_attendance,
        attendance_weight=payload.attendance_weight,
        good_threshold=payload.good_threshold,
        attention_threshold=payload.attention_threshold,
        alpha_threshold=payload.alpha_threshold,
        late_threshold=payload.late_threshold,
        truancy_threshold=payload.truancy_threshold,
    )
    cards = (
        db.query(ReportCard)
        .options(selectinload(ReportCard.subjects))
        .filter(
            ReportCard.academic_year_id == term.academic_year_id,
            ReportCard.semester == term.semester,
        )
        .all()
    )
    draft_cards = [card for card in cards if card.status != ReportStatus.FINAL]
    final_cards = [card for card in cards if card.status == ReportStatus.FINAL]
    card_subject_ids: dict[UUID, set[UUID]] = {}
    all_subject_ids: set[UUID] = set()
    scored_subjects: dict[UUID, set[UUID]] = defaultdict(set)
    if draft_cards:
        for scored_student_id, scored_subject_id in (
            db.query(AssessmentScore.student_id, AssessmentScore.subject_id)
            .filter(
                AssessmentScore.term_id == term.id,
                AssessmentScore.student_id.in_(
                    [card.student_id for card in draft_cards]
                ),
            )
            .distinct()
            .all()
        ):
            scored_subjects[scored_student_id].add(scored_subject_id)
    for card in draft_cards:
        subject_ids = {
            getattr(item, "id", item)
            for item in get_expected_subjects(
                db, term.academic_year_id, card.rombel_id
            )
        }
        existing_ids = {row.subject_id for row in card.subjects}
        subject_ids |= existing_ids | scored_subjects.get(card.student_id, set())
        card_subject_ids[card.id] = subject_ids
        all_subject_ids |= subject_ids
    context = (
        load_component_context(
            db,
            term,
            student_ids=[card.student_id for card in draft_cards],
            subject_ids=list(all_subject_ids),
        )
        if draft_cards and all_subject_ids
        else None
    )
    evaluated = changed = incomplete = 0
    for card in draft_cards:
        existing = {row.subject_id: row for row in card.subjects}
        for subject_id in card_subject_ids.get(card.id, set()):
            result = calculate_for_student_subject(
                context, proposal, card.student_id, subject_id
            )
            evaluated += 1
            if result["final"] is None:
                incomplete += 1
                continue
            row = existing.get(subject_id)
            stored = float(row.final_score) if row and row.final_score is not None else None
            if stored != result["final"]:
                changed += 1
    warnings = []
    if final_cards:
        warnings.append(
            f"{len(final_cards)} rapor FINAL tidak dihitung ulang dan tetap memakai snapshot."
        )
    if incomplete:
        warnings.append(
            f"{incomplete} mapel belum lengkap dan akan menahan finalisasi."
        )
    if changed:
        warnings.append(
            f"{changed} nilai mapel pada rapor DRAFT akan berubah saat rapor dibuka atau difinalisasi."
        )
    return AssessmentSchemePreviewOut(
        term_id=term.id,
        normalized_weights=normalized_weights(proposal),
        draft_card_count=len(draft_cards),
        final_card_count=len(final_cards),
        subjects_evaluated=evaluated,
        subjects_changed=changed,
        subjects_incomplete=incomplete,
        warnings=warnings,
    )


@router.post("/assessment-schemes", response_model=AssessmentSchemeOut)
def create_assessment_scheme(
    payload: AssessmentSchemeCreate,
    current: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    term = _term_or_404(db, payload.term_id)
    previous = (
        db.query(AssessmentScheme)
        .filter(AssessmentScheme.term_id == term.id)
        .order_by(AssessmentScheme.version.desc())
        .all()
    )
    version = (previous[0].version if previous else 0) + 1
    for scheme in previous:
        if scheme.is_active:
            scheme.is_active = False
    now = datetime.now(timezone.utc)
    scheme = AssessmentScheme(
        term_id=term.id,
        version=version,
        is_active=True,
        include_daily=payload.include_daily,
        daily_weight=payload.daily_weight,
        include_mid=payload.include_mid,
        mid_weight=payload.mid_weight,
        include_exam=payload.include_exam,
        exam_weight=payload.exam_weight,
        include_attendance=payload.include_attendance,
        attendance_weight=payload.attendance_weight,
        good_threshold=payload.good_threshold,
        attention_threshold=payload.attention_threshold,
        alpha_threshold=payload.alpha_threshold,
        late_threshold=payload.late_threshold,
        truancy_threshold=payload.truancy_threshold,
        created_by=current.id,
        created_at=now,
    )
    db.add(scheme)
    db.commit()
    db.refresh(scheme)
    return _scheme_out(db, scheme)


def _validate_exam_context(
    db: Session,
    current: User,
    term: AcademicTerm,
    rombel_id: UUID,
    subject_id: UUID,
) -> tuple[Rombel, Subject]:
    year = db.get(AcademicYear, term.academic_year_id)
    rombel = db.get(Rombel, rombel_id)
    subject = db.get(Subject, subject_id)
    if year is None:
        raise HTTPException(status_code=404, detail="Tahun ajaran tidak ditemukan")
    if rombel is None or rombel.academic_year_id != year.id:
        raise HTTPException(
            status_code=422, detail="Rombel tidak sesuai dengan tahun ajaran"
        )
    if subject is None:
        raise HTTPException(status_code=404, detail="Mata pelajaran tidak ditemukan")
    scope = resolve_erapor_scope(db, current)
    require_subject_access(scope, year.id, rombel.id, subject.id)
    return rombel, subject


def _exam_matrix(
    db: Session,
    current: User,
    term: AcademicTerm,
    rombel: Rombel,
    subject: Subject,
    component: AssessmentComponent,
) -> ExamGradeMatrixOut:
    students = (
        db.query(Student)
        .filter(Student.rombel_id == rombel.id, Student.is_active.is_(True))
        .order_by(Student.full_name, Student.id)
        .all()
    )
    cards = {
        card.student_id: card
        for card in db.query(ReportCard)
        .filter(
            ReportCard.academic_year_id == term.academic_year_id,
            ReportCard.semester == term.semester,
            ReportCard.student_id.in_([student.id for student in students]),
        )
        .all()
    }
    scores = {
        row.student_id: row
        for row in db.query(AssessmentScore)
        .filter(
            AssessmentScore.term_id == term.id,
            AssessmentScore.subject_id == subject.id,
            AssessmentScore.component == component.value,
            AssessmentScore.student_id.in_([student.id for student in students]),
        )
        .all()
    }
    rows = []
    for student in students:
        score = scores.get(student.id)
        card = cards.get(student.id)
        locked = bool(card and card.status == ReportStatus.FINAL)
        rows.append(
            ExamGradeStudent(
                student_id=student.id,
                full_name=student.full_name,
                nisn=student.nisn,
                card_status=card.status if card else None,
                grade_locked=locked,
                knowledge_score=(
                    float(score.knowledge_score)
                    if score and score.knowledge_score is not None
                    else None
                ),
                skills_score=(
                    float(score.skills_score)
                    if score and score.skills_score is not None
                    else None
                ),
            )
        )
    return ExamGradeMatrixOut(
        term_id=term.id,
        academic_year_id=term.academic_year_id,
        semester=term.semester,
        rombel_id=rombel.id,
        subject_id=subject.id,
        subject_name=subject.name,
        component=component,
        can_edit=True,
        students=rows,
    )


@router.get("/exam-grades", response_model=ExamGradeMatrixOut)
def get_exam_grades(
    term_id: UUID,
    rombel_id: UUID,
    subject_id: UUID,
    component: AssessmentComponent = Query(...),
    current: User = Depends(require_admin_or_guru),
    db: Session = Depends(get_db),
):
    term = _term_or_404(db, term_id)
    rombel, subject = _validate_exam_context(
        db, current, term, rombel_id, subject_id
    )
    return _exam_matrix(db, current, term, rombel, subject, component)


@router.put("/exam-grades", response_model=ExamGradeSaved)
def save_exam_grades(
    payload: ExamGradeBatch,
    term_id: UUID,
    rombel_id: UUID,
    subject_id: UUID,
    component: AssessmentComponent = Query(...),
    current: User = Depends(require_admin_or_guru),
    db: Session = Depends(get_db),
):
    term = _term_or_404(db, term_id)
    rombel, subject = _validate_exam_context(
        db, current, term, rombel_id, subject_id
    )
    student_ids = [entry.student_id for entry in payload.entries]
    if len(set(student_ids)) != len(student_ids):
        raise HTTPException(status_code=422, detail="Siswa tidak boleh duplikat")
    students = (
        db.query(Student)
        .filter(Student.id.in_(student_ids), Student.rombel_id == rombel.id)
        .all()
    )
    if len(students) != len(student_ids):
        raise HTTPException(
            status_code=422, detail="Ada siswa yang bukan anggota rombel yang dipilih"
        )
    cards = {
        card.student_id: card
        for card in db.query(ReportCard)
        .filter(
            ReportCard.academic_year_id == term.academic_year_id,
            ReportCard.semester == term.semester,
            ReportCard.student_id.in_(student_ids),
        )
        .with_for_update()
        .all()
    }
    scores = {
        row.student_id: row
        for row in db.query(AssessmentScore)
        .filter(
            AssessmentScore.term_id == term.id,
            AssessmentScore.subject_id == subject.id,
            AssessmentScore.component == component.value,
            AssessmentScore.student_id.in_(student_ids),
        )
        .all()
    }
    now = datetime.now(timezone.utc)
    saved = 0
    cleared = 0
    for entry in payload.entries:
        card = cards.get(entry.student_id)
        if card and card.status == ReportStatus.FINAL:
            existing = scores.get(entry.student_id)
            existing_knowledge = (
                float(existing.knowledge_score)
                if existing and existing.knowledge_score is not None
                else None
            )
            existing_skills = (
                float(existing.skills_score)
                if existing and existing.skills_score is not None
                else None
            )
            if (
                existing_knowledge != entry.knowledge_score
                or existing_skills != entry.skills_score
            ):
                raise HTTPException(
                    status_code=409,
                    detail=f"Rapor {card.student_name} sudah final dan nilai terkunci",
                )
            continue
        row = scores.get(entry.student_id)
        if entry.knowledge_score is None and entry.skills_score is None:
            if row is not None:
                db.delete(row)
                cleared += 1
            continue
        if row is None:
            row = AssessmentScore(
                term_id=term.id,
                subject_id=subject.id,
                student_id=entry.student_id,
                component=component.value,
                created_at=now,
            )
            db.add(row)
        row.knowledge_score = entry.knowledge_score
        row.skills_score = entry.skills_score
        row.updated_by = current.id
        row.updated_at = now
        saved += 1
    db.commit()
    matrix = _exam_matrix(db, current, term, rombel, subject, component)
    return ExamGradeSaved(
        saved_count=saved, cleared_count=cleared, students=matrix.students
    )


def _dashboard_classes(
    db: Session, current: User, year_id: UUID
) -> list[Rombel]:
    scope = resolve_erapor_scope(db, current)
    if scope.is_admin:
        return (
            db.query(Rombel)
            .filter(Rombel.academic_year_id == year_id)
            .order_by(Rombel.name)
            .all()
        )
    year_rombels = (
        db.query(Rombel)
        .filter(Rombel.academic_year_id == year_id)
        .order_by(Rombel.name)
        .all()
    )
    return [
        rombel
        for rombel in year_rombels
        if rombel.academic_year_id is not None
        and scope.can_access_rombel(year_id, rombel.id)
    ]


def _attendance_risk_rows(
    db: Session,
    current: User,
    term: AcademicTerm,
    classes: list[Rombel],
    students: list[Student],
) -> list[StudentAttendanceRiskRow]:
    if not students:
        return []
    if current.role != Role.ADMIN:
        # Subject teachers do not get whole-day attendance exposure.
        classes = [
            rombel for rombel in classes if rombel.homeroom_teacher_id == current.id
        ]
        if not classes:
            return []
        homeroom_class_ids = {rombel.id for rombel in classes}
        students = [
            student for student in students if student.rombel_id in homeroom_class_ids
        ]
    if not students:
        return []
    allowed_student_ids = {student.id for student in students}
    records = (
        db.query(
            DailyAttendance.student_id,
            DailyAttendance.date,
            DailyAttendance.status,
        )
        .join(ScheduleEvent, ScheduleEvent.id == DailyAttendance.schedule_event_id)
        .filter(
            DailyAttendance.student_id.in_(allowed_student_ids),
            ScheduleEvent.event_type == ScheduleEventType.KBM,
            ScheduleEvent.academic_year_id == term.academic_year_id,
            DailyAttendance.date >= term.start_date,
            DailyAttendance.date <= term.end_date,
        )
        .all()
    )
    per_student: dict[UUID, int] = defaultdict(int)
    per_day: dict[UUID, dict] = defaultdict(lambda: defaultdict(list))
    for student_id, day, status in records:
        per_student[student_id] += 1
        key = status.value if isinstance(status, AttendanceStatus) else str(status)
        per_day[student_id][day].append(key)
    rombels = {rombel.id: rombel for rombel in classes}
    scheme = active_scheme(db, term)
    alpha_threshold = scheme.alpha_threshold if scheme else 3
    late_threshold = scheme.late_threshold if scheme else 3
    truancy_threshold = scheme.truancy_threshold if scheme else 2
    rows = []
    for student in students:
        days = per_day.get(student.id, {})
        alpha_days = 0
        truancy_days = 0
        late_sessions = 0
        for statuses in days.values():
            has_alpha = "ALPA" in statuses
            has_present = "HADIR" in statuses or "TERLAMBAT" in statuses
            if has_alpha and not has_present:
                alpha_days += 1
            if has_alpha and has_present:
                truancy_days += 1
            late_sessions += statuses.count("TERLAMBAT")
        needs = (
            (alpha_threshold > 0 and alpha_days >= alpha_threshold)
            or (late_threshold > 0 and late_sessions >= late_threshold)
            or (truancy_threshold > 0 and truancy_days >= truancy_threshold)
        )
        rombel = rombels.get(student.rombel_id)
        rows.append(
            StudentAttendanceRiskRow(
                student_id=student.id,
                student_name=student.full_name,
                rombel_id=rombel.id if rombel else student.rombel_id,
                rombel_name=rombel.name if rombel else "",
                alpha_days=alpha_days,
                late_sessions=late_sessions,
                truancy_days=truancy_days,
                recorded_sessions=per_student.get(student.id, 0),
                needs_attention=needs,
            )
        )
    rows.sort(
        key=lambda row: (
            not row.needs_attention,
            -(row.alpha_days + row.truancy_days),
            -row.late_sessions,
            row.student_name,
        )
    )
    return rows


@router.get("/dashboard/academic", response_model=AcademicDashboardOut)
def academic_dashboard(
    term_id: UUID,
    rombel_id: UUID | None = Query(None),
    subject_id: UUID | None = Query(None),
    current: User = Depends(require_admin_or_guru),
    db: Session = Depends(get_db),
):
    from app.services.report_cards import get_expected_subjects

    term = _term_or_404(db, term_id)
    scope = resolve_erapor_scope(db, current)
    classes = _dashboard_classes(db, current, term.academic_year_id)
    if rombel_id is not None:
        rombel = db.get(Rombel, rombel_id)
        if rombel is None or rombel.academic_year_id != term.academic_year_id:
            raise HTTPException(status_code=422, detail="Rombel tidak sesuai periode")
        if not scope.can_access_rombel(term.academic_year_id, rombel.id):
            raise HTTPException(status_code=403, detail="Anda tidak memiliki akses ke kelas ini")
        classes = [rombel]
    if subject_id is not None:
        subject = db.get(Subject, subject_id)
        if subject is None:
            raise HTTPException(status_code=404, detail="Mata pelajaran tidak ditemukan")
        if current.role != Role.ADMIN and not any(
            scope.can_grade(term.academic_year_id, rombel.id, subject.id)
            for rombel in classes
        ):
            raise HTTPException(status_code=403, detail="Anda tidak memiliki akses ke mapel ini")
    class_ids = {rombel.id for rombel in classes}
    students = (
        db.query(Student)
        .filter(Student.rombel_id.in_(class_ids), Student.is_active.is_(True))
        .order_by(Student.full_name)
        .all()
        if class_ids
        else []
    )
    student_ids = [student.id for student in students]
    scheme = active_scheme(db, term)

    # Build the subject set per class: scheduled subjects plus any subject that
    # already has evidence on the student's report card or exam component.
    class_subjects: dict[UUID, dict[UUID, Subject]] = {
        rombel.id: {} for rombel in classes
    }
    for rombel in classes:
        for subject in get_expected_subjects(db, term.academic_year_id, rombel.id):
            if subject_id is None or subject.id == subject_id:
                class_subjects[rombel.id][subject.id] = subject
    card_kkm: dict[tuple[UUID, UUID], float] = {}
    report_rows = (
        db.query(
            ReportCard.student_id,
            ReportCardSubject.subject_id,
            ReportCardSubject.kkm,
            Subject,
        )
        .select_from(ReportCardSubject)
        .join(ReportCard, ReportCard.id == ReportCardSubject.report_card_id)
        .join(Subject, Subject.id == ReportCardSubject.subject_id)
        .filter(
            ReportCard.academic_year_id == term.academic_year_id,
            ReportCard.semester == term.semester,
            ReportCard.student_id.in_(student_ids),
        )
        .all()
        if students
        else []
    )
    student_by_id = {student.id: student for student in students}
    for card_student_id, card_subject_id, kkm, subject in report_rows:
        student = student_by_id.get(card_student_id)
        if student is None:
            continue
        if subject_id is None or subject.id == subject_id:
            class_subjects[student.rombel_id][subject.id] = subject
        if kkm is not None:
            card_kkm[(card_student_id, card_subject_id)] = float(kkm)
    all_scores = (
        db.query(AssessmentScore)
        .filter(
            AssessmentScore.term_id == term.id,
            AssessmentScore.student_id.in_(student_ids),
        )
        .all()
        if students
        else []
    )
    for row in all_scores:
        student = student_by_id.get(row.student_id)
        if student is None:
            continue
        if subject_id is not None and row.subject_id != subject_id:
            continue
        subject = db.get(Subject, row.subject_id)
        if subject is not None:
            class_subjects[student.rombel_id][subject.id] = subject

    if current.role != Role.ADMIN:
        for rombel in classes:
            if rombel.homeroom_teacher_id == current.id:
                continue
            class_subjects[rombel.id] = {
                subject_id: subject
                for subject_id, subject in class_subjects[rombel.id].items()
                if scope.can_grade(term.academic_year_id, rombel.id, subject_id)
            }
    subject_ids = sorted(
        {subject.id for mapping in class_subjects.values() for subject in mapping.values()}
    )

    # UAS summary is deliberately separate from the semester composition.
    uas_scores = [row for row in all_scores if row.component == AssessmentComponent.SEMESTER.value]
    uas_by_student_subject = {
        (row.student_id, row.subject_id): row for row in uas_scores
    }
    uas_rows = []
    for rombel in classes:
        class_students = [student for student in students if student.rombel_id == rombel.id]
        for subject in class_subjects[rombel.id].values():
            entered_rows = [
                uas_by_student_subject[(student.id, subject.id)]
                for student in class_students
                if (student.id, subject.id) in uas_by_student_subject
                and (
                    uas_by_student_subject[(student.id, subject.id)].knowledge_score is not None
                    or uas_by_student_subject[(student.id, subject.id)].skills_score is not None
                )
            ]
            knowledge = [float(row.knowledge_score) for row in entered_rows if row.knowledge_score is not None]
            skills = [float(row.skills_score) for row in entered_rows if row.skills_score is not None]
            kkm_candidates = [
                card_kkm[(student.id, subject.id)]
                for student in class_students
                if (student.id, subject.id) in card_kkm
            ]
            kkm = (
                kkm_candidates[0]
                if kkm_candidates
                else (
                    float(subject.default_kkm)
                    if subject.default_kkm is not None
                    else 75.0
                )
            )
            below = sum(
                1
                for row in entered_rows
                if (row.knowledge_score is not None and float(row.knowledge_score) < kkm)
                or (row.skills_score is not None and float(row.skills_score) < kkm)
            )
            uas_rows.append(
                UASSummaryRow(
                    rombel_id=rombel.id,
                    rombel_name=rombel.name,
                    subject_id=subject.id,
                    subject_name=subject.name,
                    student_count=len(class_students),
                    entered_count=len(entered_rows),
                    completion_percentage=(
                        round(len(entered_rows) * 100 / len(class_students))
                        if class_students
                        else 0
                    ),
                    average_knowledge=round(sum(knowledge) / len(knowledge), 2) if knowledge else None,
                    average_skills=round(sum(skills) / len(skills), 2) if skills else None,
                    kkm=kkm,
                    below_kkm_count=below,
                )
            )
    uas_rows.sort(key=lambda row: (row.rombel_name, row.subject_name))

    context = (
        load_component_context(
            db,
            term,
            student_ids=student_ids,
            subject_ids=subject_ids,
        )
        if scheme is not None and students and subject_ids
        else None
    )
    manual_rows: dict[tuple[UUID, UUID], ReportCardSubject] = {}
    if students and scheme is None:
        for row in (
            db.query(ReportCardSubject)
            .join(ReportCard, ReportCard.id == ReportCardSubject.report_card_id)
            .filter(
                ReportCard.academic_year_id == term.academic_year_id,
                ReportCard.semester == term.semester,
                ReportCard.student_id.in_(student_ids),
            )
            .all()
        ):
            manual_rows[(row.report_card.student_id, row.subject_id)] = row
    rombels_by_id = {rombel.id: rombel for rombel in classes}
    achievement_rows = []
    for student in students:
        knowledge_values: list[float] = []
        skill_values: list[float] = []
        assessed = 0
        incomplete = 0
        for subject in class_subjects.get(student.rombel_id, {}).values():
            if scheme is not None:
                result = calculate_for_student_subject(
                    context, scheme, student.id, subject.id
                )
                p, k, final = result["knowledge"], result["skills"], result["final"]
                if final is None:
                    incomplete += 1
            else:
                stored = manual_rows.get((student.id, subject.id))
                p = float(stored.knowledge_score) if stored and stored.knowledge_score is not None else None
                k = float(stored.skills_score) if stored and stored.skills_score is not None else None
                final = float(stored.final_score) if stored and stored.final_score is not None else None
            if final is None:
                continue
            assessed += 1
            if p is not None:
                knowledge_values.append(p)
            if k is not None:
                skill_values.append(k)
        avg_p = round(sum(knowledge_values) / len(knowledge_values), 2) if knowledge_values else None
        avg_k = round(sum(skill_values) / len(skill_values), 2) if skill_values else None
        good_threshold = float(scheme.good_threshold) if scheme else 85.0
        attention = float(scheme.attention_threshold) if scheme else 75.0
        rombel = rombels_by_id.get(student.rombel_id)
        if rombel is None:
            continue
        achievement_rows.append(
            StudentAchievementRow(
                student_id=student.id,
                student_name=student.full_name,
                rombel_id=rombel.id,
                rombel_name=rombel.name,
                average_knowledge=avg_p,
                average_skills=avg_k,
                assessed_subjects=assessed,
                incomplete_subjects=incomplete,
                is_good=(
                    (avg_p is not None and avg_p >= good_threshold)
                    or (avg_k is not None and avg_k >= good_threshold)
                ),
                needs_improvement=(
                    (avg_p is not None and avg_p < attention)
                    or (avg_k is not None and avg_k < attention)
                ),
            )
        )
    achievement_rows.sort(
        key=lambda row: (
            not row.is_good,
            -(row.average_knowledge or 0),
            -(row.average_skills or 0),
            row.student_name,
        )
    )
    attendance_rows = _attendance_risk_rows(db, current, term, classes, students)
    return AcademicDashboardOut(
        term=_term_out(db, term),
        rombel_id=rombel_id,
        subject_id=subject_id,
        good_threshold=float(scheme.good_threshold) if scheme else 85.0,
        attention_threshold=float(scheme.attention_threshold) if scheme else 75.0,
        alpha_threshold=scheme.alpha_threshold if scheme else 3,
        late_threshold=scheme.late_threshold if scheme else 3,
        truancy_threshold=scheme.truancy_threshold if scheme else 2,
        formula_active=scheme is not None,
        uas_summary=uas_rows,
        students=achievement_rows,
        attendance=attendance_rows,
    )
