from datetime import datetime, timezone
from io import BytesIO
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.db import get_db
from app.deps import require_admin_or_guru, require_admin
from app.models import (
    AcademicYear,
    ERaporSettingsAudit,
    Extracurricular,
    ExtracurricularGrade,
    ReportCard,
    ReportCardSubject,
    ReportStatus,
    Role,
    Rombel,
    Semester,
    Student,
    Subject,
    User,
)
from app.schemas import (
    AcademicYearOut,
    BatchGradesOut,
    BatchGradesRequest,
    BatchPdfRequest,
    BulkFinalizeFailure,
    BulkFinalizeOut,
    BulkFinalizeRequest,
    ERaporContextOut,
    ERaporHomeroomContextOut,
    ERaporGradeContext,
    ERaporGradeContextOut,
    ERaporHomeroomRombel,
    ERaporHomeroomStudent,
    ERaporHomeroomUpdate,
    ERaporOverview,
    ERaporProfile,
    ERaporRombelOption,
    ERaporRosterOut,
    ERaporRosterStudent,
    ERaporSettingsAuditOut,
    ERaporSettingsOut,
    ERaporSettingsPreviewOut,
    ERaporSettingsUpdate,
    ExtracurricularGradeSuggestion,
    ExtracurricularPlanOut,
    GradeMatrixOut,
    GradeMatrixStudent,
    PaginatedResponse,
    ReportCardOut,
    ReportCardRankUpdate,
    ReportCardSummary,
    ReportCardUpdate,
    ReportPaperSettingsOut,
    PredicateIntervalRule,
    PredicateRule,
    PredicateThreshold,
    ReportPaperSettingsUpdate,
    SubjectInputProgress,
    SubjectOption,
)
from app.services.report_cards import (
    PREDICATES,
    KKM_PREDICATE_A_OFFSET,
    KKM_PREDICATE_B_OFFSET,
    KKM_PREDICATE_C_OFFSET,
    KKM_INTERVAL_ROUNDING,
    class_rank_map,
    compute_final_score,
    create_report_card_pdf,
    ensure_card,
    finalize_card,
    get_card,
    get_expected_subjects,
    get_graded_subject_ids,
    homeroom_details,
    predicate_for,
    resolve_headmaster_name,
    resolve_report_extracurriculars,
    serialize_card_summary,
    subject_input_progress,
    sync_card_extracurriculars,
    sync_card_parent_name,
    teacher_graded_activity_ids,
    update_card_extracurriculars,
    update_card_subjects,
)
from app.services.report_paper import ReportPaper
from app.services.assessment_grading import (
    active_scheme,
    calculate_for_student_subject,
    find_term,
    load_component_context,
    sync_card_for_active_scheme,
)
from app.services.erapor_settings import (
    apply_paper_settings,
    apply_settings,
    count_draft_cards,
    grading_mode_for_year,
    paper_for_card,
    paper_signature,
    preview_settings,
    resolve_settings,
)
from app.services.erapor_access import (
    context_years_and_rombels,
    require_rombel_access,
    require_subject_access,
    resolve_erapor_scope,
)
from app.services.attendance_records import local_today
from app.services.school_profile import (
    current_headmaster,
    get_school_branding,
    get_school_profile,
    headmaster_for_date,
)
from app.services.subject_order import effective_subject_sort_order

router = APIRouter(prefix="/api/v1/erapor")

PERSONALITY_OPTIONS = ("Sangat Baik", "Baik", "Cukup", "Kurang")
PERSONALITY_FIELDS = {
    "behavior_score": "Kelakuan",
    "diligence_score": "Kerajinan",
    "neatness_score": "Kerapian",
}


def _validate_personality_updates(
    values: dict[str, str | None], card: ReportCard | None
) -> None:
    """Accept the four standard ratings, or an untouched legacy value."""
    for field, value in values.items():
        if value is None or value in PERSONALITY_OPTIONS:
            continue
        current = getattr(card, field, None) if card is not None else None
        if value == current:
            continue
        raise HTTPException(
            status_code=422,
            detail=(
                f"Nilai {PERSONALITY_FIELDS[field]} harus salah satu dari: "
                + ", ".join(PERSONALITY_OPTIONS)
            ),
        )


def _require_homeroom_access(current: User, rombel: Rombel) -> None:
    if current.role == Role.ADMIN:
        return
    if rombel.homeroom_teacher_id != current.id:
        raise HTTPException(
            status_code=403,
            detail="Anda bukan wali kelas untuk kelas ini",
        )


def _homeroom_student_out(
    student: Student, card: ReportCard | None, rombel_id: UUID
) -> ERaporHomeroomStudent:
    if card is None:
        return ERaporHomeroomStudent(
            student_id=student.id,
            full_name=student.full_name,
            nisn=student.nisn,
        )
    return ERaporHomeroomStudent(
        student_id=student.id,
        full_name=student.full_name,
        nisn=student.nisn,
        card_id=card.id,
        status=card.status,
        rombel_conflict=card.rombel_id != rombel_id,
        sick_days=card.sick_days,
        permission_days=card.permission_days,
        absent_days=card.absent_days,
        behavior_score=card.behavior_score,
        diligence_score=card.diligence_score,
        neatness_score=card.neatness_score,
        homeroom_notes=card.homeroom_notes,
        updated_at=card.updated_at,
    )


def _validate_context(
    db: Session, academic_year_id: UUID, rombel_id: UUID
) -> tuple[AcademicYear, Rombel]:
    year = db.get(AcademicYear, academic_year_id)
    if not year:
        raise HTTPException(status_code=404, detail="Tahun ajaran tidak ditemukan")
    rombel = db.get(Rombel, rombel_id)
    if not rombel:
        raise HTTPException(status_code=404, detail="Rombel tidak ditemukan")
    if rombel.academic_year_id != year.id:
        raise HTTPException(
            status_code=422,
            detail="Rombel tidak sesuai dengan tahun ajaran yang dipilih",
        )
    return year, rombel


def _card_or_404(
    db: Session, student_id: UUID, academic_year_id: UUID, semester: Semester
) -> ReportCard:
    card = get_card(db, student_id, academic_year_id, semester)
    if not card:
        raise HTTPException(status_code=404, detail="Rapor siswa belum dibuat")
    return card


def _entry_row(card: ReportCard, subject_id: UUID) -> ReportCardSubject | None:
    return next((row for row in card.subjects if row.subject_id == subject_id), None)


def _settings_out(db: Session, resolved) -> ERaporSettingsOut:
    row = resolved.row
    updated_by = db.get(User, row.updated_by) if row and row.updated_by else None
    return ERaporSettingsOut(
        academic_year_id=resolved.academic_year.id,
        academic_year_name=resolved.academic_year.year_name,
        grading_mode=resolved.grading_mode,
        paper=_paper_out(resolved.paper),
        draft_card_count=count_draft_cards(db, resolved.academic_year.id),
        is_configured=resolved.is_configured,
        updated_at=row.updated_at if row else None,
        updated_by_name=updated_by.full_name if updated_by else None,
    )


def _paper_out(paper: ReportPaper) -> ReportPaperSettingsOut:
    return ReportPaperSettingsOut(
        size=paper.size,
        margin=paper.margin,
        custom_width_mm=paper.custom_width_mm,
        custom_height_mm=paper.custom_height_mm,
        page_width_mm=paper.page_width_mm,
        page_height_mm=paper.page_height_mm,
        margins_mm=paper.margins_mm,
        content_width_mm=paper.content_width_mm,
    )


def _upsert_subject_row(
    db: Session,
    card: ReportCard,
    subject: Subject,
    entry,
    actor: User,
    kkm: float | None = None,
    interval_length: float | None = None,
) -> int:
    now = datetime.now(timezone.utc)
    row = _entry_row(card, subject.id)
    description = (entry.description or "").strip() or None
    if (
        entry.knowledge_score is None
        and entry.skills_score is None
        and entry.final_score is None
        and description is None
    ):
        if row is not None:
            card.subjects.remove(row)
            card.updated_by = actor.id
            card.updated_at = now
            return -1
        return 0
    resolved_kkm = kkm if kkm is not None else subject.default_kkm
    resolved_interval_length = (
        interval_length
        if interval_length is not None
        else subject.default_interval_length
    )
    final, predicate = compute_final_score(
        card.grading_mode,
        entry.knowledge_score,
        entry.skills_score,
        entry.final_score,
        resolved_kkm,
        resolved_interval_length,
    )
    if row is None:
        row = ReportCardSubject(
            report_card=card,
            subject_id=subject.id,
            created_at=now,
        )
        card.subjects.append(row)
    row.subject_name = subject.name
    row.category = subject.category or "WAJIB"
    row.sort_order = effective_subject_sort_order(subject.sort_order)
    row.kkm = resolved_kkm
    row.interval_length = resolved_interval_length
    row.knowledge_score = entry.knowledge_score
    row.skills_score = entry.skills_score
    row.final_score = final
    row.predicate = predicate
    row.description = description
    row.updated_at = now
    card.updated_by = actor.id
    card.updated_at = now
    return 1


def _predicate_rule() -> PredicateRule:
    return PredicateRule(
        type="KKM_OFFSET",
        a_offset=KKM_PREDICATE_A_OFFSET,
        b_offset=KKM_PREDICATE_B_OFFSET,
        c_offset=KKM_PREDICATE_C_OFFSET,
        fallback=[
            PredicateThreshold(min=minimum, label=label)
            for minimum, label in PREDICATES
        ]
        + [PredicateThreshold(min=0, label="D")],
        interval_rule=PredicateIntervalRule(
            type="KKM_INTERVAL", rounding=KKM_INTERVAL_ROUNDING
        ),
    )


@router.get("/profile", response_model=ERaporProfile)
def erapor_profile(
    academic_year_id: UUID | None = Query(None),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    branding = get_school_branding(db)
    headmaster = headmaster_for_date(db, local_today()) or current_headmaster(db)
    resolved = resolve_settings(db, academic_year_id)
    return ERaporProfile(
        school_name=branding.name,
        school_short_name=branding.short_name,
        school_logo_url=branding.logo_url,
        school_address=branding.address,
        school_city=branding.city,
        school_npsn=branding.npsn,
        grading_mode=resolved.grading_mode,
        predicates=[{"min": minimum, "label": label} for minimum, label in PREDICATES]
        + [{"min": 0, "label": "D"}],
        predicate_rule=_predicate_rule(),
        batch_limit=get_settings().report_batch_limit,
        current_headmaster_name=headmaster.name if headmaster else None,
        school_report_place=branding.report_place,
        paper=_paper_out(resolved.paper),
    )


@router.get("/context", response_model=ERaporContextOut)
def erapor_context(
    academic_year_id: UUID | None = Query(None),
    current: User = Depends(require_admin_or_guru),
    db: Session = Depends(get_db),
):
    scope = resolve_erapor_scope(db, current)
    resolved = resolve_settings(db, academic_year_id)
    years, rombels = context_years_and_rombels(db, scope)
    homeroom_ids = set(scope.homeroom_rombel_ids)
    return ERaporContextOut(
        role=current.role,
        teacher_id=scope.teacher_id,
        is_homeroom_teacher=scope.is_homeroom_teacher,
        is_subject_teacher=scope.is_subject_teacher,
        subject_names=list(scope.subject_names),
        grading_mode=resolved.grading_mode,
        predicate_rule=_predicate_rule(),
        academic_years=[AcademicYearOut.model_validate(year) for year in years],
        rombels=[
            ERaporRombelOption(
                id=rombel.id,
                name=rombel.name,
                class_level=rombel.class_level,
                academic_year_id=rombel.academic_year_id,
                is_homeroom=rombel.id in homeroom_ids,
            )
            for rombel in rombels
        ],
    )


@router.get("/homeroom/context", response_model=ERaporHomeroomContextOut)
def erapor_homeroom_context(
    current: User = Depends(require_admin_or_guru),
    db: Session = Depends(get_db),
):
    rombels_query = (
        db.query(Rombel)
        .filter(Rombel.academic_year_id.is_not(None))
        .order_by(Rombel.name, Rombel.id)
    )
    if current.role != Role.ADMIN:
        rombels_query = rombels_query.filter(Rombel.homeroom_teacher_id == current.id)
    rombels = rombels_query.all()
    year_ids = {rombel.academic_year_id for rombel in rombels}
    years = (
        db.query(AcademicYear)
        .filter(AcademicYear.id.in_(year_ids))
        .order_by(AcademicYear.year_name.desc(), AcademicYear.id)
        .all()
        if year_ids
        else []
    )
    return ERaporHomeroomContextOut(
        academic_years=[AcademicYearOut.model_validate(year) for year in years],
        rombels=[
            ERaporHomeroomRombel(
                id=rombel.id,
                name=rombel.name,
                class_level=rombel.class_level,
                academic_year_id=rombel.academic_year_id,
            )
            for rombel in rombels
            if rombel.academic_year_id is not None
        ],
    )


@router.get("/homeroom/students", response_model=list[ERaporHomeroomStudent])
def erapor_homeroom_students(
    academic_year_id: UUID,
    semester: Semester,
    rombel_id: UUID,
    current: User = Depends(require_admin_or_guru),
    db: Session = Depends(get_db),
):
    _, rombel = _validate_context(db, academic_year_id, rombel_id)
    _require_homeroom_access(current, rombel)
    students = (
        db.query(Student)
        .filter(
            Student.rombel_id == rombel_id,
            Student.is_active.is_(True),
        )
        .order_by(Student.full_name, Student.id)
        .all()
    )
    cards = (
        {
            card.student_id: card
            for card in db.query(ReportCard)
            .filter(
                ReportCard.academic_year_id == academic_year_id,
                ReportCard.semester == semester,
                ReportCard.student_id.in_([student.id for student in students]),
            )
            .all()
        }
        if students
        else {}
    )
    return [
        _homeroom_student_out(student, cards.get(student.id), rombel_id)
        for student in students
    ]


@router.put("/homeroom/students/{student_id}", response_model=ERaporHomeroomStudent)
def save_homeroom_student(
    student_id: UUID,
    payload: ERaporHomeroomUpdate,
    current: User = Depends(require_admin_or_guru),
    db: Session = Depends(get_db),
):
    year, rombel = _validate_context(db, payload.academic_year_id, payload.rombel_id)
    _require_homeroom_access(current, rombel)
    student = db.get(Student, student_id)
    if not student or not student.is_active:
        raise HTTPException(
            status_code=422, detail="Siswa tidak ditemukan atau tidak aktif"
        )
    if student.rombel_id != rombel.id:
        raise HTTPException(
            status_code=422, detail="Siswa bukan anggota kelas yang dipilih"
        )
    card = get_card(db, student_id, payload.academic_year_id, payload.semester)
    if card is not None and card.status == ReportStatus.FINAL:
        raise HTTPException(status_code=409, detail="Rapor sudah final")
    if card is not None and card.rombel_id != rombel.id:
        raise HTTPException(
            status_code=409,
            detail="Rapor siswa tercatat di kelas lain untuk tahun ajaran ini",
        )
    _validate_personality_updates(
        {
            "behavior_score": payload.behavior_score,
            "diligence_score": payload.diligence_score,
            "neatness_score": payload.neatness_score,
        },
        card,
    )
    if card is None:
        card, _ = ensure_card(
            db,
            student=student,
            rombel=rombel,
            academic_year=year,
            semester=payload.semester,
            actor=current,
            grading_mode=grading_mode_for_year(db, year.id),
        )
    card.sick_days = payload.sick_days
    card.permission_days = payload.permission_days
    card.absent_days = payload.absent_days
    card.behavior_score = payload.behavior_score
    card.diligence_score = payload.diligence_score
    card.neatness_score = payload.neatness_score
    card.homeroom_notes = payload.homeroom_notes
    card.updated_by = current.id
    card.updated_at = datetime.now(timezone.utc)
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise
    return _homeroom_student_out(student, card, rombel.id)


@router.get("/settings", response_model=ERaporSettingsOut)
def get_erapor_settings(
    academic_year_id: UUID | None = Query(None),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return _settings_out(db, resolve_settings(db, academic_year_id))


@router.put("/settings", response_model=ERaporSettingsOut)
def update_erapor_settings(
    payload: ERaporSettingsUpdate,
    academic_year_id: UUID | None = Query(None),
    current: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    resolved = resolve_settings(db, academic_year_id)
    try:
        apply_settings(
            db,
            resolved.academic_year,
            current,
            grading_mode=payload.grading_mode,
            paper_size=payload.paper.size.value,
            paper_width_mm=payload.paper.custom_width_mm,
            paper_height_mm=payload.paper.custom_height_mm,
            paper_margin=payload.paper.margin.value,
        )
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise
    return _settings_out(db, resolve_settings(db, resolved.academic_year.id))


@router.post("/settings/preview", response_model=ERaporSettingsPreviewOut)
def preview_erapor_settings(
    payload: ERaporSettingsUpdate,
    academic_year_id: UUID | None = Query(None),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    resolved = resolve_settings(db, academic_year_id)
    return ERaporSettingsPreviewOut(
        **preview_settings(db, resolved.academic_year, payload.grading_mode)
    )


@router.get("/settings/history", response_model=list[ERaporSettingsAuditOut])
def erapor_settings_history(
    academic_year_id: UUID | None = Query(None),
    limit: int = Query(20, ge=1, le=100),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    resolved = resolve_settings(db, academic_year_id)
    rows = (
        db.query(ERaporSettingsAudit)
        .filter(ERaporSettingsAudit.academic_year_id == resolved.academic_year.id)
        .order_by(ERaporSettingsAudit.created_at.desc())
        .limit(limit)
        .all()
    )
    return [ERaporSettingsAuditOut.model_validate(row) for row in rows]


@router.get("/paper-settings", response_model=ReportPaperSettingsOut)
def get_paper_settings(
    academic_year_id: UUID | None = Query(None),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return _paper_out(resolve_settings(db, academic_year_id).paper)


@router.put("/paper-settings", response_model=ReportPaperSettingsOut)
def update_paper_settings(
    payload: ReportPaperSettingsUpdate,
    academic_year_id: UUID | None = Query(None),
    current: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    resolved = resolve_settings(db, academic_year_id)
    paper = apply_paper_settings(
        db,
        resolved.academic_year,
        current,
        paper_size=payload.size.value,
        paper_width_mm=payload.custom_width_mm,
        paper_height_mm=payload.custom_height_mm,
        paper_margin=payload.margin.value,
    )
    db.commit()
    return _paper_out(paper)


@router.get("/subjects", response_model=list[SubjectOption])
def list_subject_options(
    academic_year_id: UUID,
    rombel_id: UUID,
    semester: Semester | None = None,
    current: User = Depends(require_admin_or_guru),
    db: Session = Depends(get_db),
):
    _validate_context(db, academic_year_id, rombel_id)
    scope = resolve_erapor_scope(db, current)
    require_rombel_access(scope, academic_year_id, rombel_id)
    expected = get_expected_subjects(db, academic_year_id, rombel_id)
    graded_ids = (
        get_graded_subject_ids(db, academic_year_id, semester, rombel_id)
        if semester
        else set()
    )
    active_subjects = (
        db.query(Subject)
        .filter(Subject.is_active.is_(True))
        .order_by(Subject.name, Subject.id)
        .all()
    )
    expected_ids = {subject.id for subject in expected}
    by_id = {subject.id: subject for subject in expected}
    for subject in active_subjects:
        by_id.setdefault(subject.id, subject)
    allowed_ids = scope.allowed_subject_ids(
        academic_year_id, rombel_id, set(by_id.keys())
    )
    return [
        SubjectOption(
            id=subject.id,
            code=subject.code,
            name=subject.name,
            category=subject.category or "WAJIB",
            sort_order=effective_subject_sort_order(subject.sort_order),
            default_kkm=(
                float(subject.default_kkm) if subject.default_kkm is not None else None
            ),
            default_interval_length=(
                float(subject.default_interval_length)
                if subject.default_interval_length is not None
                else None
            ),
            is_active=subject.is_active,
            in_schedule=subject.id in expected_ids,
            has_grades=subject.id in graded_ids,
        )
        for subject in sorted(
            (subject for subject in by_id.values() if subject.id in allowed_ids),
            key=lambda item: (
                effective_subject_sort_order(item.sort_order),
                item.name.lower(),
            ),
        )
    ]


@router.get("/overview", response_model=ERaporOverview)
def overview(
    academic_year_id: UUID,
    semester: Semester,
    rombel_id: UUID,
    current: User = Depends(require_admin_or_guru),
    db: Session = Depends(get_db),
):
    _validate_context(db, academic_year_id, rombel_id)
    scope = resolve_erapor_scope(db, current)
    require_rombel_access(scope, academic_year_id, rombel_id)
    students = (
        db.query(func.count(Student.id))
        .filter(Student.rombel_id == rombel_id, Student.is_active.is_(True))
        .scalar()
        or 0
    )
    cards_query = db.query(ReportCard).filter(
        ReportCard.academic_year_id == academic_year_id,
        ReportCard.semester == semester,
        ReportCard.rombel_id == rombel_id,
    )
    cards = cards_query.count()
    finalized = cards_query.filter(ReportCard.status == ReportStatus.FINAL).count()
    draft = cards - finalized
    graded_subjects = (
        db.query(func.count(func.distinct(ReportCardSubject.subject_id)))
        .join(ReportCard, ReportCard.id == ReportCardSubject.report_card_id)
        .filter(
            ReportCard.academic_year_id == academic_year_id,
            ReportCard.semester == semester,
            ReportCard.rombel_id == rombel_id,
            or_(
                ReportCardSubject.knowledge_score.is_not(None),
                ReportCardSubject.skills_score.is_not(None),
                ReportCardSubject.final_score.is_not(None),
            ),
        )
        .scalar()
        or 0
    )
    last_updated = (
        db.query(func.max(ReportCard.updated_at))
        .filter(
            ReportCard.academic_year_id == academic_year_id,
            ReportCard.semester == semester,
            ReportCard.rombel_id == rombel_id,
        )
        .scalar()
    )
    return ERaporOverview(
        students=students,
        cards=cards,
        finalized=finalized,
        draft=draft,
        subjects_with_grades=graded_subjects,
        expected_subjects=len(get_expected_subjects(db, academic_year_id, rombel_id)),
        last_updated=last_updated,
    )


@router.get("/grade-contexts", response_model=ERaporGradeContextOut)
def recent_grade_contexts(
    limit: int = Query(default=20, ge=1, le=100),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    last_updated = func.max(ReportCardSubject.updated_at).label("last_updated_at")
    rows = (
        db.query(
            ReportCard.academic_year_id,
            AcademicYear.year_name.label("academic_year_name"),
            ReportCard.semester,
            ReportCard.rombel_id,
            Rombel.name.label("rombel_name"),
            ReportCardSubject.subject_id,
            Subject.name.label("subject_name"),
            func.count(ReportCardSubject.id).label("graded_students"),
            last_updated,
        )
        .select_from(ReportCardSubject)
        .join(ReportCard, ReportCard.id == ReportCardSubject.report_card_id)
        .join(Student, Student.id == ReportCard.student_id)
        .join(AcademicYear, AcademicYear.id == ReportCard.academic_year_id)
        .join(Rombel, Rombel.id == ReportCard.rombel_id)
        .join(Subject, Subject.id == ReportCardSubject.subject_id)
        .filter(
            Student.is_active.is_(True),
            or_(
                ReportCardSubject.knowledge_score.is_not(None),
                ReportCardSubject.skills_score.is_not(None),
                ReportCardSubject.final_score.is_not(None),
            ),
        )
        .group_by(
            ReportCard.academic_year_id,
            AcademicYear.year_name,
            ReportCard.semester,
            ReportCard.rombel_id,
            Rombel.name,
            ReportCardSubject.subject_id,
            Subject.name,
        )
        .order_by(
            last_updated.desc(),
            AcademicYear.year_name.desc(),
            Rombel.name,
            Subject.name,
        )
        .limit(limit)
        .all()
    )
    return ERaporGradeContextOut(
        items=[ERaporGradeContext(**row._mapping) for row in rows]
    )


@router.get("/grades", response_model=GradeMatrixOut)
def grade_matrix(
    academic_year_id: UUID,
    semester: Semester,
    rombel_id: UUID,
    subject_id: UUID,
    current: User = Depends(require_admin_or_guru),
    db: Session = Depends(get_db),
):
    _validate_context(db, academic_year_id, rombel_id)
    scope = resolve_erapor_scope(db, current)
    require_subject_access(scope, academic_year_id, rombel_id, subject_id)
    subject = db.get(Subject, subject_id)
    if not subject:
        raise HTTPException(status_code=404, detail="Mata pelajaran tidak ditemukan")
    students = (
        db.query(Student)
        .filter(Student.rombel_id == rombel_id, Student.is_active.is_(True))
        .order_by(Student.full_name, Student.id)
        .all()
    )
    cards = {
        card.student_id: card
        for card in db.query(ReportCard)
        .options(selectinload(ReportCard.subjects))
        .filter(
            ReportCard.academic_year_id == academic_year_id,
            ReportCard.semester == semester,
            ReportCard.rombel_id == rombel_id,
        )
        .all()
    }
    matrix_kkm = None
    for card in cards.values():
        grade = _entry_row(card, subject.id)
        if grade and grade.kkm is not None:
            matrix_kkm = float(grade.kkm)
            break
    if matrix_kkm is None and subject.default_kkm is not None:
        matrix_kkm = float(subject.default_kkm)
    matrix_interval_length = None
    for card in cards.values():
        grade = _entry_row(card, subject.id)
        if grade and grade.interval_length is not None:
            matrix_interval_length = float(grade.interval_length)
            break
    if matrix_interval_length is None and subject.default_interval_length is not None:
        matrix_interval_length = float(subject.default_interval_length)
    term = find_term(db, academic_year_id, semester)
    scheme = active_scheme(db, term)
    context = (
        load_component_context(
            db,
            term,
            student_ids=[student.id for student in students],
            subject_ids=[subject.id],
        )
        if term is not None and scheme is not None
        else None
    )
    rows = []
    for student in students:
        card = cards.get(student.id)
        grade = _entry_row(card, subject.id) if card else None
        if scheme is not None and not (card and card.status == ReportStatus.FINAL):
            result = calculate_for_student_subject(
                context, scheme, student.id, subject.id
            )
            rows.append(
                GradeMatrixStudent(
                    student_id=student.id,
                    full_name=student.full_name,
                    nisn=student.nisn,
                    card_id=card.id if card else None,
                    status=card.status if card else None,
                    knowledge_score=result["knowledge"],
                    skills_score=result["skills"],
                    final_score=result["final"],
                    predicate=predicate_for(
                        result["final"], matrix_kkm, matrix_interval_length
                    ),
                    description=grade.description if grade else None,
                    missing_sources=result["missing"],
                    grade_breakdown=result,
                )
            )
            continue
        rows.append(
            GradeMatrixStudent(
                student_id=student.id,
                full_name=student.full_name,
                nisn=student.nisn,
                card_id=card.id if card else None,
                status=card.status if card else None,
                knowledge_score=(
                    float(grade.knowledge_score)
                    if grade and grade.knowledge_score is not None
                    else None
                ),
                skills_score=(
                    float(grade.skills_score)
                    if grade and grade.skills_score is not None
                    else None
                ),
                final_score=(
                    float(grade.final_score)
                    if grade and grade.final_score is not None
                    else None
                ),
                predicate=grade.predicate if grade else None,
                description=grade.description if grade else None,
            )
        )
    return GradeMatrixOut(
        academic_year_id=academic_year_id,
        semester=semester,
        rombel_id=rombel_id,
        subject_id=subject.id,
        subject_name=subject.name,
        kkm=matrix_kkm,
        interval_length=matrix_interval_length,
        formula_active=scheme is not None,
        scheme_version=scheme.version if scheme else None,
        students=rows,
    )


@router.put("/grades", response_model=BatchGradesOut)
def save_grades(
    payload: BatchGradesRequest,
    current: User = Depends(require_admin_or_guru),
    db: Session = Depends(get_db),
):
    _validate_context(db, payload.academic_year_id, payload.rombel_id)
    scheme = active_scheme(
        db, find_term(db, payload.academic_year_id, payload.semester)
    )
    if scheme is not None:
        raise HTTPException(
            status_code=409,
            detail=(
                "Nilai semester periode ini dihitung dari komponen. "
                "Ubah nilai harian, Mid/UAS, atau absensi, bukan nilai akhir langsung."
            ),
        )
    scope = resolve_erapor_scope(db, current)
    require_subject_access(
        scope, payload.academic_year_id, payload.rombel_id, payload.subject_id
    )
    subject = db.get(Subject, payload.subject_id)
    if not subject:
        raise HTTPException(status_code=404, detail="Mata pelajaran tidak ditemukan")
    student_ids = [entry.student_id for entry in payload.entries]
    students = {
        student.id: student
        for student in db.query(Student)
        .filter(Student.id.in_(student_ids), Student.is_active.is_(True))
        .all()
    }
    missing = [student_id for student_id in student_ids if student_id not in students]
    if missing:
        raise HTTPException(
            status_code=422,
            detail="Ada siswa yang tidak ditemukan atau tidak aktif",
        )
    if any(student.rombel_id != payload.rombel_id for student in students.values()):
        raise HTTPException(
            status_code=422,
            detail="Ada siswa yang bukan anggota rombel yang dipilih",
        )
    cards = {
        card.student_id: card
        for card in db.query(ReportCard)
        .options(selectinload(ReportCard.subjects))
        .filter(
            ReportCard.academic_year_id == payload.academic_year_id,
            ReportCard.semester == payload.semester,
            ReportCard.student_id.in_(student_ids),
        )
        .all()
    }
    finalized = [
        card.student_name
        for card in cards.values()
        if card.status == ReportStatus.FINAL
    ]
    if finalized:
        raise HTTPException(
            status_code=409,
            detail="Rapor sudah final untuk: " + ", ".join(sorted(finalized)),
        )
    other_rombel = [
        card.student_name
        for card in cards.values()
        if card.rombel_id != payload.rombel_id
    ]
    if other_rombel:
        raise HTTPException(
            status_code=409,
            detail="Rapor tercatat di rombel lain untuk: "
            + ", ".join(sorted(other_rombel)),
        )
    saved = 0
    cleared = 0
    created = 0
    try:
        for entry in payload.entries:
            student = students[entry.student_id]
            card = cards.get(student.id)
            if card is None:
                card, was_created = ensure_card(
                    db,
                    student=student,
                    rombel=db.get(Rombel, payload.rombel_id),
                    academic_year=db.get(AcademicYear, payload.academic_year_id),
                    semester=payload.semester,
                    actor=current,
                    grading_mode=grading_mode_for_year(
                        db, payload.academic_year_id
                    ),
                )
                cards[student.id] = card
                created += int(was_created)
            changed = _upsert_subject_row(
                db,
                card,
                subject,
                entry,
                current,
                payload.kkm,
                payload.interval_length,
            )
            if changed > 0:
                saved += 1
            elif changed < 0:
                cleared += 1
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise
    return BatchGradesOut(
        saved_count=saved,
        cleared_count=cleared,
        cards_created=created,
    )


def _report_card_out(db: Session, card: ReportCard) -> ReportCardOut:
    sync_card_parent_name(db, card)
    result = ReportCardOut.model_validate(card)
    teacher_ids = teacher_graded_activity_ids(
        db, card.student_id, card.academic_year_id, card.semester
    )
    result = result.model_copy(
        update={
            "extracurriculars": [
                item.model_copy(
                    update={
                        "from_teacher": item.extracurricular_id in teacher_ids
                    }
                )
                for item in result.extracurriculars
            ]
        }
    )
    ranks = class_rank_map(db, card.academic_year_id, card.semester, card.rombel_id)
    rank, class_size = ranks.get(card.id, (None, None))
    return result.model_copy(update={"class_rank": rank, "class_size": class_size})


@router.get("/cards", response_model=PaginatedResponse[ReportCardSummary])
def list_cards(
    academic_year_id: UUID,
    semester: Semester,
    rombel_id: UUID | None = None,
    status: ReportStatus | None = None,
    q: str | None = Query(default=None, max_length=100),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=50, ge=1, le=100),
    current: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    year = db.get(AcademicYear, academic_year_id)
    if not year:
        raise HTTPException(status_code=404, detail="Tahun ajaran tidak ditemukan")
    if rombel_id:
        _validate_context(db, academic_year_id, rombel_id)
    query = (
        db.query(ReportCard)
        .options(selectinload(ReportCard.subjects))
        .filter(
            ReportCard.academic_year_id == academic_year_id,
            ReportCard.semester == semester,
        )
    )
    if rombel_id:
        query = query.filter(ReportCard.rombel_id == rombel_id)
    if status:
        query = query.filter(ReportCard.status == status)
    if q and (search := q.strip()):
        query = query.filter(
            or_(
                ReportCard.student_name.ilike(f"%{search}%"),
                ReportCard.nis.ilike(f"%{search}%"),
                ReportCard.nisn.ilike(f"%{search}%"),
            )
        )
    total = query.count()
    cards = (
        query.order_by(ReportCard.student_name, ReportCard.id)
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )
    for card in cards:
        sync_card_for_active_scheme(db, card, current)
    db.commit()
    return PaginatedResponse[ReportCardSummary](
        items=[ReportCardSummary(**serialize_card_summary(card)) for card in cards],
        total=total,
        page=page,
        limit=limit,
    )


@router.get("/rapor/students", response_model=ERaporRosterOut)
def list_rapor_students(
    academic_year_id: UUID,
    semester: Semester,
    rombel_id: UUID,
    current: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    _validate_context(db, academic_year_id, rombel_id)
    students = (
        db.query(Student)
        .filter(Student.rombel_id == rombel_id, Student.is_active.is_(True))
        .order_by(Student.full_name, Student.id)
        .all()
    )
    cards_by_student = {}
    if students:
        cards = (
            db.query(ReportCard)
            .options(selectinload(ReportCard.subjects))
            .filter(
                ReportCard.academic_year_id == academic_year_id,
                ReportCard.semester == semester,
                ReportCard.rombel_id == rombel_id,
                ReportCard.student_id.in_([student.id for student in students]),
            )
            .all()
        )
        for card in cards:
            sync_card_for_active_scheme(db, card, current)
        db.commit()
        cards_by_student = {card.student_id: card for card in cards}
    expected_subjects = get_expected_subjects(db, academic_year_id, rombel_id)
    rows = []
    for student in students:
        card = cards_by_student.get(student.id)
        rows.append(
            ERaporRosterStudent(
                student_id=student.id,
                student_name=student.full_name,
                nisn=student.nisn,
                card=(
                    ReportCardSummary(**serialize_card_summary(card))
                    if card is not None
                    else None
                ),
                progress=SubjectInputProgress(
                    **subject_input_progress(card, expected_subjects)
                ),
            )
        )
    return ERaporRosterOut(items=rows, total=len(rows))


@router.get(
    "/cards/{student_id}/extracurricular-suggestions",
    response_model=list[ExtracurricularGradeSuggestion],
)
def extracurricular_grade_suggestions(
    student_id: UUID,
    academic_year_id: UUID,
    semester: Semester,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    if not db.get(Student, student_id):
        raise HTTPException(status_code=404, detail="Siswa tidak ditemukan")
    rows = (
        db.query(ExtracurricularGrade, Extracurricular)
        .join(
            Extracurricular,
            Extracurricular.id == ExtracurricularGrade.extracurricular_id,
        )
        .filter(
            ExtracurricularGrade.student_id == student_id,
            ExtracurricularGrade.semester == semester,
            Extracurricular.academic_year_id == academic_year_id,
            or_(
                ExtracurricularGrade.score.is_not(None),
                ExtracurricularGrade.description.is_not(None),
            ),
        )
        .order_by(Extracurricular.sort_order, Extracurricular.name)
        .all()
    )
    return [
        ExtracurricularGradeSuggestion(
            extracurricular_id=activity.id,
            name=activity.name,
            score=grade.score,
            description=grade.description,
        )
        for grade, activity in rows
    ]


@router.get(
    "/cards/{student_id}/extracurriculars",
    response_model=list[ExtracurricularPlanOut],
)
def report_extracurriculars(
    student_id: UUID,
    academic_year_id: UUID,
    semester: Semester,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    student = db.get(Student, student_id)
    if not student:
        raise HTTPException(status_code=404, detail="Siswa tidak ditemukan")
    if not db.get(AcademicYear, academic_year_id):
        raise HTTPException(status_code=404, detail="Tahun ajaran tidak ditemukan")
    rows = resolve_report_extracurriculars(
        db, student_id, academic_year_id, semester
    )
    return [
        ExtracurricularPlanOut(
            extracurricular_id=row.extracurricular_id,
            name=row.name,
            score=row.score,
            description=row.description,
            sort_order=row.sort_order,
            from_teacher=row.from_teacher,
        )
        for row in rows
    ]


@router.get("/cards/{student_id}", response_model=ReportCardOut)
def get_report_card(
    student_id: UUID,
    academic_year_id: UUID,
    semester: Semester,
    current: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    card = _card_or_404(db, student_id, academic_year_id, semester)
    sync_card_for_active_scheme(db, card, current)
    sync_card_extracurriculars(db, card)
    db.commit()
    return _report_card_out(db, card)


@router.put("/cards/{student_id}", response_model=ReportCardOut)
def save_report_card(
    student_id: UUID,
    payload: ReportCardUpdate,
    academic_year_id: UUID,
    semester: Semester,
    current: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    student = db.get(Student, student_id)
    if not student:
        raise HTTPException(status_code=404, detail="Siswa tidak ditemukan")
    year_mode = grading_mode_for_year(db, academic_year_id)
    card = get_card(db, student_id, academic_year_id, semester)
    created = False
    if card is None:
        if not payload.rombel_id:
            raise HTTPException(
                status_code=422, detail="Rombel wajib diisi saat membuat rapor"
            )
        year, rombel = _validate_context(db, academic_year_id, payload.rombel_id)
        if student.rombel_id != rombel.id:
            raise HTTPException(
                status_code=422, detail="Siswa bukan anggota rombel yang dipilih"
            )
        card, created = ensure_card(
            db,
            student=student,
            rombel=rombel,
            academic_year=year,
            semester=semester,
            actor=current,
            grading_mode=year_mode,
        )
    elif card.status == ReportStatus.FINAL:
        raise HTTPException(status_code=409, detail="Rapor sudah final")
    elif payload.rombel_id and payload.rombel_id != card.rombel_id:
        year, rombel = _validate_context(db, academic_year_id, payload.rombel_id)
        if student.rombel_id != rombel.id:
            raise HTTPException(
                status_code=422, detail="Siswa bukan anggota rombel yang dipilih"
            )
        card.rombel_id = rombel.id
        card.rombel_name = rombel.name
        card.class_level = rombel.class_level or rombel.name
        card.nis = student.nis
        card.nisn = student.nisn
        card.parent_name = student.parent_name
        card.homeroom_teacher_name, card.homeroom_teacher_nip = homeroom_details(
            rombel, db
        )
    profile = get_school_profile(db)
    card.parent_name = student.parent_name
    if profile:
        card.report_place = profile.report_place
    if card.status == ReportStatus.DRAFT and card.grading_mode != year_mode:
        # Mode is locked by the per-year E-Rapor settings. Align legacy DRAFT
        # cards silently instead of accepting a per-card override.
        card.grading_mode = year_mode
        for row in card.subjects:
            row.final_score, row.predicate = compute_final_score(
                card.grading_mode,
                row.knowledge_score,
                row.skills_score,
                row.final_score,
                row.kkm,
                row.interval_length,
            )
    card.homeroom_notes = payload.homeroom_notes
    card.sick_days = payload.sick_days
    card.permission_days = payload.permission_days
    card.absent_days = payload.absent_days
    fields = payload.model_fields_set
    _validate_personality_updates(
        {
            field: getattr(payload, field)
            for field in PERSONALITY_FIELDS
            if field in fields
        },
        card,
    )
    if "behavior_score" in fields:
        card.behavior_score = payload.behavior_score
    if "diligence_score" in fields:
        card.diligence_score = payload.diligence_score
    if "neatness_score" in fields:
        card.neatness_score = payload.neatness_score
    if payload.extracurriculars is not None:
        update_card_extracurriculars(db, card, payload.extracurriculars, current)
    if payload.subjects is not None:
        update_card_subjects(db, card, payload.subjects, current)
    sync_card_for_active_scheme(db, card, current)
    sync_card_extracurriculars(db, card)
    card.updated_by = current.id
    card.updated_at = datetime.now(timezone.utc)
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(card)
    return _report_card_out(db, card)


@router.delete("/cards/{student_id}", status_code=204)
def delete_report_card(
    student_id: UUID,
    academic_year_id: UUID,
    semester: Semester,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    card = _card_or_404(db, student_id, academic_year_id, semester)
    if card.status == ReportStatus.FINAL:
        raise HTTPException(status_code=409, detail="Rapor final tidak dapat dihapus")
    db.delete(card)
    db.commit()


@router.put("/cards/{student_id}/rank", response_model=ReportCardOut)
def update_report_rank(
    student_id: UUID,
    payload: ReportCardRankUpdate,
    academic_year_id: UUID,
    semester: Semester,
    current: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    card = _card_or_404(db, student_id, academic_year_id, semester)
    value = payload.class_rank
    card.class_rank_override = value if value else None
    # Peringkat adalah koreksi administratif, sehingga tetap dapat diubah admin
    # meskipun rapor sudah FINAL.
    card.updated_by = current.id
    card.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(card)
    return _report_card_out(db, card)


@router.post("/cards/{student_id}/finalize", response_model=ReportCardOut)
def finalize_report_card(
    student_id: UUID,
    academic_year_id: UUID,
    semester: Semester,
    current: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    card = _card_or_404(db, student_id, academic_year_id, semester)
    finalize_card(db, card, current)
    db.commit()
    db.refresh(card)
    return _report_card_out(db, card)


@router.post("/cards/finalize-bulk", response_model=BulkFinalizeOut)
def finalize_report_cards_by_rombel(
    payload: BulkFinalizeRequest,
    current: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    _validate_context(db, payload.academic_year_id, payload.rombel_id)
    students = (
        db.query(Student)
        .filter(
            Student.rombel_id == payload.rombel_id,
            Student.is_active.is_(True),
        )
        .order_by(Student.full_name, Student.id)
        .all()
    )
    cards_by_student: dict[UUID, ReportCard] = {}
    if students:
        cards = (
            db.query(ReportCard)
            .options(selectinload(ReportCard.subjects))
            .filter(
                ReportCard.academic_year_id == payload.academic_year_id,
                ReportCard.semester == payload.semester,
                ReportCard.student_id.in_([student.id for student in students]),
            )
            .all()
        )
        cards_by_student = {card.student_id: card for card in cards}

    finalized = 0
    already_final = 0
    failures: list[BulkFinalizeFailure] = []
    try:
        for student in students:
            card = cards_by_student.get(student.id)
            if card is None:
                failures.append(
                    BulkFinalizeFailure(
                        student_id=student.id,
                        student_name=student.full_name,
                        reason="Rapor belum dibuat",
                    )
                )
                continue
            if card.rombel_id != payload.rombel_id:
                failures.append(
                    BulkFinalizeFailure(
                        student_id=student.id,
                        student_name=student.full_name,
                        reason="Rapor tercatat di rombel lain",
                    )
                )
                continue
            if card.status == ReportStatus.FINAL:
                already_final += 1
                continue
            try:
                # One incomplete card must not abort the rest of the rombel.
                with db.begin_nested():
                    finalize_card(db, card, current)
                finalized += 1
            except HTTPException as exc:
                failures.append(
                    BulkFinalizeFailure(
                        student_id=student.id,
                        student_name=student.full_name,
                        reason=str(exc.detail),
                    )
                )
        db.commit()
    except Exception:
        db.rollback()
        raise

    if not students:
        message = "Tidak ada siswa aktif di rombel ini."
    else:
        parts = []
        if finalized:
            parts.append(f"{finalized} rapor difinalisasi")
        if already_final:
            parts.append(f"{already_final} rapor sudah final")
        if failures:
            parts.append(f"{len(failures)} rapor belum dapat difinalisasi")
        message = (
            ", ".join(parts) + "." if parts else "Tidak ada rapor untuk difinalisasi."
        )
    return BulkFinalizeOut(
        finalized_count=finalized,
        already_final_count=already_final,
        failures=failures,
        message=message,
    )


@router.post("/cards/{student_id}/reopen", response_model=ReportCardOut)
def reopen_report_card(
    student_id: UUID,
    academic_year_id: UUID,
    semester: Semester,
    current: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    card = _card_or_404(db, student_id, academic_year_id, semester)
    if card.status != ReportStatus.DRAFT:
        card.status = ReportStatus.DRAFT
        card.updated_by = current.id
        card.updated_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(card)
    return _report_card_out(db, card)


@router.get("/cards/{student_id}/pdf")
def export_report_card(
    student_id: UUID,
    academic_year_id: UUID,
    semester: Semester,
    current: User = Depends(require_admin_or_guru),
    db: Session = Depends(get_db),
):
    card = get_card(db, student_id, academic_year_id, semester)
    if current.role != Role.ADMIN:
        target_rombel_id = card.rombel_id if card is not None else None
        if target_rombel_id is None:
            student = db.get(Student, student_id)
            if student is None:
                raise HTTPException(status_code=404, detail="Siswa tidak ditemukan")
            target_rombel_id = student.rombel_id
        if target_rombel_id is None:
            raise HTTPException(
                status_code=403, detail="Anda bukan wali kelas untuk siswa ini"
            )
        target_rombel = db.get(Rombel, target_rombel_id)
        if target_rombel is None:
            raise HTTPException(status_code=404, detail="Rombel tidak ditemukan")
        _require_homeroom_access(current, target_rombel)
    if card is None:
        raise HTTPException(status_code=404, detail="Rapor siswa belum dibuat")
    sync_card_for_active_scheme(db, card, current)
    sync_card_extracurriculars(db, card)
    sync_card_parent_name(db, card)
    db.commit()
    branding = get_school_branding(db)
    rank_info = class_rank_map(db, card.academic_year_id, card.semester, card.rombel_id)
    pdf = create_report_card_pdf(
        [card],
        branding,
        {card.id: resolve_headmaster_name(db, card)},
        rank_info,
        paper=paper_for_card(db, card),
    )
    filename = f"rapor-{card.nisn or student_id}-{card.semester.value.lower()}.pdf"
    return _pdf_response(pdf, filename)


@router.post("/batch-pdf")
def export_report_cards(
    payload: BatchPdfRequest,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    _validate_context(db, payload.academic_year_id, payload.rombel_id)
    query = (
        db.query(ReportCard)
        .options(
            selectinload(ReportCard.subjects),
            selectinload(ReportCard.extracurriculars),
            selectinload(ReportCard.academic_year),
        )
        .filter(
            ReportCard.academic_year_id == payload.academic_year_id,
            ReportCard.semester == payload.semester,
            ReportCard.rombel_id == payload.rombel_id,
        )
    )
    if payload.student_ids:
        query = query.filter(ReportCard.student_id.in_(payload.student_ids))
    limit = get_settings().report_batch_limit
    cards = query.order_by(ReportCard.student_name).limit(limit + 1).all()
    if not cards:
        raise HTTPException(status_code=422, detail="Tidak ada rapor untuk dicetak")
    for card in cards:
        sync_card_for_active_scheme(db, card, _)
        sync_card_extracurriculars(db, card)
        sync_card_parent_name(db, card)
    db.commit()
    if len(cards) > limit:
        raise HTTPException(
            status_code=422,
            detail=f"Cetak batch dibatasi maksimal {limit} rapor per file",
        )
    branding = get_school_branding(db)
    headmaster_names = {card.id: resolve_headmaster_name(db, card) for card in cards}
    rank_info = class_rank_map(
        db, payload.academic_year_id, payload.semester, payload.rombel_id
    )
    papers = [paper_for_card(db, card) for card in cards]
    if len({paper_signature(paper) for paper in papers}) > 1:
        raise HTTPException(
            status_code=422,
            detail=(
                "Rapor dalam batch memakai pengaturan kertas yang berbeda. "
                "Cetak rapor tersebut secara satuan."
            ),
        )
    pdf = create_report_card_pdf(
        cards,
        branding,
        headmaster_names,
        rank_info,
        paper=papers[0],
    )
    return _pdf_response(pdf, "rapor-batch.pdf")


def _pdf_response(pdf: bytes, filename: str) -> StreamingResponse:
    return StreamingResponse(
        BytesIO(pdf),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "private, no-store",
        },
    )
