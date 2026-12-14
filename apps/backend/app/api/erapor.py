from datetime import datetime, timezone
from io import BytesIO
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.db import get_db
from app.deps import current_user, require_admin
from app.models import (
    AcademicYear,
    ERaporSettingsAudit,
    ReportCard,
    ReportCardSubject,
    ReportStatus,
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
    ERaporContextOut,
    ERaporOverview,
    ERaporProfile,
    ERaporRombelOption,
    ERaporSettingsAuditOut,
    ERaporSettingsOut,
    ERaporSettingsPreviewOut,
    ERaporSettingsUpdate,
    GradeMatrixOut,
    GradeMatrixStudent,
    PaginatedResponse,
    ReportCardOut,
    ReportCardSummary,
    ReportCardUpdate,
    ReportPaperSettingsOut,
    PredicateRule,
    PredicateThreshold,
    ReportPaperSettingsUpdate,
    SubjectOption,
)
from app.services.report_cards import (
    PREDICATES,
    KKM_PREDICATE_A_OFFSET,
    KKM_PREDICATE_B_OFFSET,
    KKM_PREDICATE_C_OFFSET,
    class_rank_map,
    compute_final_score,
    create_report_card_pdf,
    ensure_card,
    finalize_card,
    get_card,
    get_expected_subjects,
    get_graded_subject_ids,
    homeroom_details,
    resolve_headmaster_name,
    serialize_card_summary,
    update_card_extracurriculars,
    update_card_subjects,
)
from app.services.report_paper import ReportPaper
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
    final, predicate = compute_final_score(
        card.grading_mode,
        entry.knowledge_score,
        entry.skills_score,
        entry.final_score,
        resolved_kkm,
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
    row.knowledge_score = entry.knowledge_score
    row.skills_score = entry.skills_score
    row.final_score = final
    row.predicate = predicate
    row.description = description
    row.updated_at = now
    card.updated_by = actor.id
    card.updated_at = now
    return 1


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
        predicate_rule=PredicateRule(
            type="KKM_OFFSET",
            a_offset=KKM_PREDICATE_A_OFFSET,
            b_offset=KKM_PREDICATE_B_OFFSET,
            c_offset=KKM_PREDICATE_C_OFFSET,
            fallback=[
                PredicateThreshold(min=minimum, label=label)
                for minimum, label in PREDICATES
            ]
            + [PredicateThreshold(min=0, label="D")],
        ),
        batch_limit=get_settings().report_batch_limit,
        current_headmaster_name=headmaster.name if headmaster else None,
        school_report_place=branding.report_place,
        paper=_paper_out(resolved.paper),
    )


@router.get("/context", response_model=ERaporContextOut)
def erapor_context(
    academic_year_id: UUID | None = Query(None),
    current: User = Depends(current_user),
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
        academic_years=[
            AcademicYearOut.model_validate(year) for year in years
        ],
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
    current: User = Depends(current_user),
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
    current: User = Depends(current_user),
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


@router.get("/grades", response_model=GradeMatrixOut)
def grade_matrix(
    academic_year_id: UUID,
    semester: Semester,
    rombel_id: UUID,
    subject_id: UUID,
    current: User = Depends(current_user),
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
    rows = []
    for student in students:
        card = cards.get(student.id)
        grade = _entry_row(card, subject.id) if card else None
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
        students=rows,
    )


@router.put("/grades", response_model=BatchGradesOut)
def save_grades(
    payload: BatchGradesRequest,
    current: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    _validate_context(db, payload.academic_year_id, payload.rombel_id)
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
                db, card, subject, entry, current, payload.kkm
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
    result = ReportCardOut.model_validate(card)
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
    _: User = Depends(require_admin),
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
    return PaginatedResponse[ReportCardSummary](
        items=[ReportCardSummary(**serialize_card_summary(card)) for card in cards],
        total=total,
        page=page,
        limit=limit,
    )


@router.get("/cards/{student_id}", response_model=ReportCardOut)
def get_report_card(
    student_id: UUID,
    academic_year_id: UUID,
    semester: Semester,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    card = _card_or_404(db, student_id, academic_year_id, semester)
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
            )
    card.homeroom_notes = payload.homeroom_notes
    card.sick_days = payload.sick_days
    card.permission_days = payload.permission_days
    card.absent_days = payload.absent_days
    fields = payload.model_fields_set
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
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    card = _card_or_404(db, student_id, academic_year_id, semester)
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
