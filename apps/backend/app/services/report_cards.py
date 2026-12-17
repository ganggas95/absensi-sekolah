from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from io import BytesIO
from pathlib import Path
from uuid import UUID, uuid4
from xml.sax.saxutils import escape

from fastapi import HTTPException
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import registerFontFamily
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable,
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from sqlalchemy import or_
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.models import (
    AcademicYear,
    Extracurricular,
    ExtracurricularGrade,
    ExtracurricularParticipant,
    GradingMode,
    ReportCard,
    ReportCardExtracurricular,
    ReportCardSubject,
    ReportStatus,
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
from app.services.number_words import (
    decimal_to_words_id,
    format_number_id,
    integer_to_words_id,
    score_to_words,
)
from app.services.report_paper import DEFAULT_REPORT_PAPER, ReportPaper
from app.services.school_profile import (
    SchoolBranding,
    current_headmaster,
    get_school_profile,
    headmaster_for_date,
)
from app.services.subject_order import effective_subject_sort_order

PREDICATES: tuple[tuple[float, str], ...] = ((90, "A"), (80, "B"), (70, "C"))
# Predikat rapor dihitung relatif terhadap KKM mapel:
# A >= KKM + 10, B >= KKM, C >= KKM - 10, selain itu D.
KKM_PREDICATE_A_OFFSET = 10.0
KKM_PREDICATE_B_OFFSET = 0.0
KKM_PREDICATE_C_OFFSET = -10.0
# When an interval length is provided, the subject uses the KKM interval rule:
# D < KKM, C <= KKM + PI, B <= KKM + 2*PI, A above that. The two boundaries are
# rounded to whole numbers using half-up rounding.
KKM_INTERVAL_ROUNDING = "INTEGER_HALF_UP"

# The assets contain four byte-identical Cambria regular files. The reports are
# rendered on the Linux server, so use the Linux copy. There is no bold face:
# the bold aliases below map back to the regular file so ReportLab's inline
# <b>/<i> markup keeps working without mixing in another typeface.
CAMBRIA_FONT_PATH = (
    Path(__file__).resolve().parents[1] / "assets" / "Cambria-Font-For-Linux.ttf"
)
CAMBRIA_FONT = "Cambria"
CAMBRIA_BOLD_FONT = "Cambria-Bold"
CAMBRIA_ITALIC_FONT = "Cambria-Italic"
CAMBRIA_BOLD_ITALIC_FONT = "Cambria-BoldItalic"
_CAMBRIA_REGISTERED = False

GRADE_TABLE_HEADER_FONT_SIZE = 7
GRADE_TABLE_CELL_PADDING = 4
K13_GRADE_HEADERS = (
    "No",
    "Mata Pelajaran",
    "Pengetahuan",
    "Keterampilan",
    "Nilai Akhir",
    "Predikat",
    "Deskripsi",
)
K13_GRADE_WIDTHS = (
    8 * mm,
    38 * mm,
    22 * mm,
    22 * mm,
    18 * mm,
    14 * mm,
    58 * mm,
)
MERDEKA_GRADE_HEADERS = (
    "No",
    "Mata Pelajaran",
    "Nilai Akhir",
    "Predikat",
    "Deskripsi",
)
MERDEKA_GRADE_WIDTHS = (10 * mm, 44 * mm, 22 * mm, 20 * mm, 84 * mm)


def register_report_card_fonts() -> None:
    """Register the bundled Cambria font for report card PDFs."""

    global _CAMBRIA_REGISTERED
    if _CAMBRIA_REGISTERED:
        return
    if not CAMBRIA_FONT_PATH.is_file():
        raise RuntimeError(
            f"Font Cambria untuk rapor tidak ditemukan: {CAMBRIA_FONT_PATH}"
        )
    for font_name in (
        CAMBRIA_FONT,
        CAMBRIA_BOLD_FONT,
        CAMBRIA_ITALIC_FONT,
        CAMBRIA_BOLD_ITALIC_FONT,
    ):
        if font_name not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(font_name, str(CAMBRIA_FONT_PATH)))
    registerFontFamily(
        CAMBRIA_FONT,
        normal=CAMBRIA_FONT,
        bold=CAMBRIA_BOLD_FONT,
        italic=CAMBRIA_ITALIC_FONT,
        boldItalic=CAMBRIA_BOLD_ITALIC_FONT,
    )
    _CAMBRIA_REGISTERED = True


def settings_grading_mode() -> GradingMode:
    value = get_settings().report_grading_mode.strip().upper()
    if value == "MERDEKA":
        return GradingMode.MERDEKA
    if value == "KKM":
        return GradingMode.KKM
    return GradingMode.K13


def _interval_decimal(value: float) -> Decimal:
    return Decimal(str(value)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )


def _round_interval_boundary(value: Decimal) -> int:
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def interval_boundaries(
    kkm: float, interval_length: float
) -> tuple[int, int]:
    """Return the rounded C/B and B/A boundaries for a KKM interval rule."""

    kkm_value = _interval_decimal(kkm)
    interval = _interval_decimal(interval_length)
    return (
        _round_interval_boundary(kkm_value + interval),
        _round_interval_boundary(kkm_value + interval * 2),
    )


def predicate_for(
    score: float | None,
    kkm: float | None = None,
    interval_length: float | None = None,
) -> str | None:
    """Return the report-card predicate for a score.

    Without an interval length, keep the legacy KKM-relative rule (A >= KKM +
    10, B >= KKM, C >= KKM - 10). With one, use D < KKM, C <= KKM + PI,
    B <= KKM + 2*PI, otherwise A, rounding the two derived boundaries to whole
    numbers. Without a KKM, keep the legacy fixed thresholds so K13/Merdeka
    cards without a default KKM still produce a grade.
    """

    if score is None:
        return None
    score_value = Decimal(str(score))
    if kkm is not None and interval_length is not None and interval_length > 0:
        kkm_value = _interval_decimal(kkm)
        interval = _interval_decimal(interval_length)
        first_boundary, second_boundary = interval_boundaries(kkm, interval_length)
        if score_value < kkm_value:
            return "D"
        if score_value <= first_boundary:
            return "C"
        if score_value <= second_boundary:
            return "B"
        return "A"
    if kkm is not None:
        score_number = float(score_value)
        kkm_number = float(kkm)
        if score_number >= kkm_number + KKM_PREDICATE_A_OFFSET:
            return "A"
        if score_number >= kkm_number + KKM_PREDICATE_B_OFFSET:
            return "B"
        if score_number >= kkm_number + KKM_PREDICATE_C_OFFSET:
            return "C"
        return "D"
    score_number = float(score_value)
    for minimum, label in PREDICATES:
        if score_number >= minimum:
            return label
    return "D"


def _number(value: float | None) -> float | None:
    return float(value) if value is not None else None


def compute_final_score(
    mode: GradingMode,
    knowledge: float | None,
    skills: float | None,
    final: float | None,
    kkm: float | None = None,
    interval_length: float | None = None,
) -> tuple[float | None, str | None]:
    knowledge = _number(knowledge)
    skills = _number(skills)
    final = _number(final)
    components = [value for value in (knowledge, skills) if value is not None]
    if mode == GradingMode.KKM:
        computed = (
            final
            if final is not None
            else (round(sum(components) / len(components), 2) if components else None)
        )
    elif mode == GradingMode.K13 and components:
        computed = round(sum(components) / len(components), 2)
    elif final is not None:
        computed = round(final, 2)
    elif components:
        computed = round(sum(components) / len(components), 2)
    else:
        computed = None
    return computed, predicate_for(computed, kkm, interval_length)


def get_expected_subjects(db: Session, academic_year_id, rombel_id) -> list[Subject]:
    return (
        db.query(Subject)
        .join(ScheduleEvent, ScheduleEvent.subject_id == Subject.id)
        .filter(
            ScheduleEvent.event_type == ScheduleEventType.KBM,
            ScheduleEvent.academic_year_id == academic_year_id,
            or_(
                ScheduleEvent.rombel_id == rombel_id,
                ScheduleEvent.additional_rombels.any(Rombel.id == rombel_id),
            ),
        )
        .distinct()
        .order_by(Subject.sort_order, Subject.name, Subject.id)
        .all()
    )


def subject_input_progress(
    card: ReportCard | None, expected_subjects: list[Subject]
) -> dict:
    """Report which report-card subjects still lack a final score.

    Required subjects are the scheduled KBM subjects for the class plus any
    subject already present on the student's card. A final score of 0 counts as
    filled. Callers should load the card's subjects up front to avoid N+1 reads.
    """
    names = {subject.id: subject.name for subject in expected_subjects}
    completed_ids: set = set()
    if card is not None:
        for row in card.subjects:
            names[row.subject_id] = row.subject_name
            if row.final_score is not None:
                completed_ids.add(row.subject_id)
    missing = [
        name for subject_id, name in names.items() if subject_id not in completed_ids
    ]
    total = len(names)
    completed = total - len(missing)
    return {
        "completed": completed,
        "total": total,
        "percentage": (completed * 100) // total if total else None,
        "missing_subjects": missing,
    }


def get_graded_subject_ids(
    db: Session, academic_year_id, semester: Semester, rombel_id
) -> set:
    rows = (
        db.query(ReportCardSubject.subject_id)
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
        .distinct()
        .all()
    )
    return {row[0] for row in rows}


def get_card(
    db: Session,
    student_id,
    academic_year_id,
    semester: Semester,
) -> ReportCard | None:
    return (
        db.query(ReportCard)
        .options(
            selectinload(ReportCard.subjects),
            selectinload(ReportCard.extracurriculars),
        )
        .filter(
            ReportCard.student_id == student_id,
            ReportCard.academic_year_id == academic_year_id,
            ReportCard.semester == semester,
        )
        .first()
    )


def homeroom_details(rombel: Rombel, db: Session) -> tuple[str | None, str | None]:
    if not rombel.homeroom_teacher_id:
        return None, None
    user = db.get(User, rombel.homeroom_teacher_id)
    if not user:
        return None, None
    teacher = (
        db.query(Teacher)
        .filter(Teacher.user_id == user.id, Teacher.is_active.is_(True))
        .first()
    )
    return user.full_name, teacher.nip if teacher else None


def homeroom_name(rombel: Rombel, db: Session) -> str | None:
    return homeroom_details(rombel, db)[0]


def ensure_card(
    db: Session,
    *,
    student: Student,
    rombel: Rombel,
    academic_year: AcademicYear,
    semester: Semester,
    actor: User,
    grading_mode: GradingMode | None = None,
) -> tuple[ReportCard, bool]:
    card = get_card(db, student.id, academic_year.id, semester)
    if card:
        return card, False
    now = datetime.now(timezone.utc)
    teacher_name, teacher_nip = homeroom_details(rombel, db)
    profile = get_school_profile(db)
    card = ReportCard(
        academic_year_id=academic_year.id,
        semester=semester,
        student_id=student.id,
        rombel_id=rombel.id,
        student_name=student.full_name,
        nis=student.nis,
        nisn=student.nisn,
        class_level=rombel.class_level or rombel.name,
        rombel_name=rombel.name,
        parent_name=student.parent_name,
        homeroom_teacher_name=teacher_name,
        homeroom_teacher_nip=teacher_nip,
        report_place=profile.report_place if profile else None,
        grading_mode=grading_mode or settings_grading_mode(),
        report_date=None,
        status=ReportStatus.DRAFT,
        sick_days=0,
        permission_days=0,
        absent_days=0,
        created_by=actor.id,
        updated_by=actor.id,
        created_at=now,
        updated_at=now,
    )
    db.add(card)
    db.flush()
    return card, True


def update_card_subjects(
    db: Session,
    card: ReportCard,
    subjects: list,
    actor: User,
) -> int:
    now = datetime.now(timezone.utc)
    existing = {row.subject_id: row for row in card.subjects}
    kept: list[ReportCardSubject] = []
    for item in subjects:
        subject = db.get(Subject, item.subject_id)
        if not subject:
            raise HTTPException(
                status_code=422, detail="Mata pelajaran tidak ditemukan"
            )
        description = (item.description or "").strip() or None
        if (
            item.knowledge_score is None
            and item.skills_score is None
            and item.final_score is None
            and description is None
        ):
            continue
        resolved_kkm = item.kkm if item.kkm is not None else subject.default_kkm
        resolved_interval_length = (
            item.interval_length
            if getattr(item, "interval_length", None) is not None
            else subject.default_interval_length
        )
        final, predicate = compute_final_score(
            card.grading_mode,
            item.knowledge_score,
            item.skills_score,
            item.final_score,
            resolved_kkm,
            resolved_interval_length,
        )
        row = existing.pop(item.subject_id, None)
        if row is None:
            row = ReportCardSubject(
                report_card=card,
                subject_id=subject.id,
                created_at=now,
            )
        row.subject_name = subject.name
        row.category = subject.category or "WAJIB"
        row.sort_order = effective_subject_sort_order(subject.sort_order)
        row.kkm = resolved_kkm
        row.interval_length = resolved_interval_length
        row.knowledge_score = item.knowledge_score
        row.skills_score = item.skills_score
        row.final_score = final
        row.predicate = predicate
        row.description = description
        row.updated_at = now
        kept.append(row)
    for row in existing.values():
        card.subjects.remove(row)
    card.subjects = kept
    card.updated_by = actor.id
    card.updated_at = now
    db.flush()
    return len(kept)


def finalize_card(db: Session, card: ReportCard, actor: User) -> ReportCard:
    # Serialize finalization with component-grade saves that lock the same row.
    db.refresh(card, with_for_update=True)
    if card.status == ReportStatus.FINAL:
        return card
    from app.services.assessment_grading import sync_card_for_active_scheme

    sync_card_for_active_scheme(db, card, actor)
    if not card.subjects:
        raise HTTPException(
            status_code=422, detail="Rapor harus memiliki minimal satu mata pelajaran"
        )
    missing = [row.subject_name for row in card.subjects if row.final_score is None]
    if missing:
        raise HTTPException(
            status_code=422,
            detail="Nilai akhir belum lengkap untuk: " + ", ".join(missing),
        )
    if card.grading_mode == GradingMode.KKM:
        missing_kkm = [row.subject_name for row in card.subjects if row.kkm is None]
        if missing_kkm:
            raise HTTPException(
                status_code=422,
                detail="KKM belum lengkap untuk: " + ", ".join(missing_kkm),
            )
    student = db.get(Student, card.student_id)
    rombel = db.get(Rombel, card.rombel_id)
    if not student or not rombel:
        raise HTTPException(
            status_code=422, detail="Data siswa atau rombel tidak ditemukan"
        )
    teacher_name, teacher_nip = homeroom_details(rombel, db)
    profile = get_school_profile(db)
    card.student_name = student.full_name
    card.nis = student.nis
    card.nisn = student.nisn
    card.class_level = rombel.class_level or rombel.name
    card.rombel_name = rombel.name
    card.parent_name = student.parent_name
    card.homeroom_teacher_name = teacher_name
    card.homeroom_teacher_nip = teacher_nip
    card.report_place = profile.report_place if profile else None
    finalized_on = local_today()
    card.report_date = finalized_on
    sync_card_extracurriculars(db, card)
    headmaster = headmaster_for_date(db, finalized_on)
    if not headmaster:
        headmaster = headmaster_for_date(db, local_today())
    if not headmaster:
        headmaster = current_headmaster(db)
    card.headmaster_name = headmaster.name if headmaster else None
    card.headmaster_nip = headmaster.nip if headmaster else None
    for row in card.subjects:
        subject = db.get(Subject, row.subject_id)
        if subject is not None:
            row.sort_order = effective_subject_sort_order(subject.sort_order)
        if (
            row.assessment_scheme_id
            and row.grade_breakdown
            and row.grade_breakdown.get("complete")
        ):
            # The active composition already produced the authoritative final
            # score; K13's manual P/K averaging must not overwrite it.
            row.predicate = predicate_for(
                row.final_score, row.kkm, row.interval_length
            )
            continue
        row.final_score, row.predicate = compute_final_score(
            card.grading_mode,
            row.knowledge_score,
            row.skills_score,
            row.final_score,
            row.kkm,
            row.interval_length,
        )
    # Snapshot the year paper so FINAL reprints do not change when settings do.
    from app.services.erapor_settings import paper_for_year

    paper = paper_for_year(db, card.academic_year_id)
    card.paper_size = paper.size.value
    card.paper_width_mm = paper.custom_width_mm
    card.paper_height_mm = paper.custom_height_mm
    card.paper_margin = paper.margin.value
    card.status = ReportStatus.FINAL
    card.updated_by = actor.id
    card.updated_at = datetime.now(timezone.utc)
    db.flush()
    return card


@dataclass(frozen=True)
class ResolvedExtracurricular:
    """Nilai ekstrakurikuler yang ditampilkan untuk satu rapor."""

    extracurricular_id: UUID
    name: str
    score: str | None
    description: str | None
    sort_order: int
    from_teacher: bool


def _grade_has_value(grade: ExtracurricularGrade | None) -> bool:
    if grade is None:
        return False
    return bool((grade.score or "").strip() or (grade.description or "").strip())


def teacher_graded_activity_ids(
    db: Session, student_id, academic_year_id, semester: Semester
) -> set[UUID]:
    """Aktivitas yang nilainya benar-benar diisi Guru Ekskul pada semester itu."""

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
        )
        .all()
    )
    return {
        activity.id for grade, activity in rows if _grade_has_value(grade)
    }


def resolve_report_extracurriculars(
    db: Session,
    student_id,
    academic_year_id,
    semester: Semester,
    existing_rows=(),
) -> list[ResolvedExtracurricular]:
    """Tentukan kegiatan yang diikuti siswa dan nilai yang berlaku untuk rapor.

    Nilai Guru Ekskul menjadi sumber utama. Bila kegiatan sudah diikuti tetapi
    guru belum mengisi nilai, isian manual yang tersimpan pada rapor (bila ada)
    dipertahankan sebagai cadangan.
    """

    memberships = (
        db.query(ExtracurricularParticipant, Extracurricular)
        .join(
            Extracurricular,
            Extracurricular.id == ExtracurricularParticipant.extracurricular_id,
        )
        .filter(
            ExtracurricularParticipant.student_id == student_id,
            Extracurricular.academic_year_id == academic_year_id,
        )
        .all()
    )
    grades = (
        db.query(ExtracurricularGrade, Extracurricular)
        .join(
            Extracurricular,
            Extracurricular.id == ExtracurricularGrade.extracurricular_id,
        )
        .filter(
            ExtracurricularGrade.student_id == student_id,
            ExtracurricularGrade.semester == semester,
            Extracurricular.academic_year_id == academic_year_id,
        )
        .all()
    )
    grade_by_activity = {activity.id: grade for grade, activity in grades}
    activities: dict[UUID, Extracurricular] = {}
    for membership, activity in memberships:
        grade = grade_by_activity.get(activity.id)
        if (membership.is_active and activity.is_active) or _grade_has_value(grade):
            activities[activity.id] = activity
    for grade, activity in grades:
        if _grade_has_value(grade):
            activities[activity.id] = activity

    existing_by_activity: dict[UUID, ReportCardExtracurricular] = {}
    for row in existing_rows:
        if row.extracurricular_id is not None:
            existing_by_activity.setdefault(row.extracurricular_id, row)

    resolved: list[ResolvedExtracurricular] = []
    for activity in sorted(
        activities.values(), key=lambda item: (item.sort_order, item.name.lower(), str(item.id))
    ):
        grade = grade_by_activity.get(activity.id)
        if _grade_has_value(grade):
            score = grade.score
            description = grade.description
            from_teacher = True
        else:
            existing = existing_by_activity.get(activity.id)
            score = existing.score if existing is not None else None
            description = existing.description if existing is not None else None
            from_teacher = False
        resolved.append(
            ResolvedExtracurricular(
                extracurricular_id=activity.id,
                name=activity.name,
                score=score,
                description=description,
                sort_order=activity.sort_order,
                from_teacher=from_teacher,
            )
        )
    return resolved


def sync_card_parent_name(db: Session, card: ReportCard) -> bool:
    """Perbarui nama wali dari data siswa untuk rapor yang belum final.

    Rapor FINAL tetap memakai nama yang tersimpan. Bila snapshot itu kosong,
    nama dari data siswa dipakai sebagai pemulihan tanpa mengubah snapshot.
    """

    if card.status == ReportStatus.FINAL and card.parent_name:
        return False
    student = db.get(Student, card.student_id)
    if student is None or card.parent_name == student.parent_name:
        return False
    card.parent_name = student.parent_name
    return True


def sync_card_extracurriculars(db: Session, card: ReportCard) -> int:
    """Selaraskan baris ekstrakurikuler rapor DRAFT dengan peserta dan nilai guru."""

    if card.status != ReportStatus.DRAFT:
        return 0
    resolved = resolve_report_extracurriculars(
        db,
        card.student_id,
        card.academic_year_id,
        card.semester,
        card.extracurriculars,
    )
    existing: dict[UUID, ReportCardExtracurricular] = {}
    for row in card.extracurriculars:
        if row.extracurricular_id is not None:
            existing.setdefault(row.extracurricular_id, row)
    now = datetime.now(timezone.utc)
    rows: list[ReportCardExtracurricular] = []
    changed = 0
    for item in resolved:
        existing_row = existing.get(item.extracurricular_id)
        if existing_row is None:
            rows.append(
                ReportCardExtracurricular(
                    id=uuid4(),
                    extracurricular_id=item.extracurricular_id,
                    name=item.name,
                    score=item.score,
                    description=item.description,
                    sort_order=item.sort_order,
                    created_at=now,
                    updated_at=now,
                )
            )
            changed += 1
            continue
        values = {
            "name": item.name,
            "score": item.score,
            "description": item.description,
            "sort_order": item.sort_order,
        }
        if any(getattr(existing_row, key) != value for key, value in values.items()):
            for key, value in values.items():
                setattr(existing_row, key, value)
            existing_row.updated_at = now
            changed += 1
        rows.append(existing_row)
    if len(rows) != len(card.extracurriculars):
        changed += abs(len(rows) - len(card.extracurriculars))
    card.extracurriculars = rows
    return changed


def update_card_extracurriculars(
    db: Session, card: ReportCard, items: list, actor: User
) -> int:
    now = datetime.now(timezone.utc)
    master_ids = [item.extracurricular_id for item in items]
    if len(master_ids) != len(set(master_ids)):
        raise HTTPException(
            status_code=422,
            detail="Ekstrakurikuler tidak boleh duplikat dalam satu rapor",
        )
    masters = (
        {
            master.id: master
            for master in db.query(Extracurricular)
            .filter(Extracurricular.id.in_(master_ids))
            .all()
        }
        if master_ids
        else {}
    )
    missing = [
        extracurricular_id
        for extracurricular_id in master_ids
        if extracurricular_id not in masters
    ]
    if missing:
        raise HTTPException(status_code=422, detail="Ekstrakurikuler tidak ditemukan")
    wrong_year = [
        master.name
        for master in masters.values()
        if master.academic_year_id != card.academic_year_id
    ]
    if wrong_year:
        raise HTTPException(
            status_code=422,
            detail="Ekstrakurikuler tidak sesuai tahun ajaran rapor: "
            + ", ".join(sorted(wrong_year)),
        )
    card.extracurriculars.clear()
    for item in items:
        master = masters[item.extracurricular_id]
        card.extracurriculars.append(
            ReportCardExtracurricular(
                extracurricular_id=master.id,
                name=master.name,
                score=(item.score or "").strip() or None,
                description=(item.description or "").strip() or None,
                sort_order=master.sort_order,
                created_at=now,
                updated_at=now,
            )
        )
    card.updated_by = actor.id
    card.updated_at = now
    db.flush()
    return len(card.extracurriculars)


def class_rank_map(
    db: Session,
    academic_year_id,
    semester: Semester,
    rombel_id,
) -> dict:
    cards = (
        db.query(ReportCard)
        .options(selectinload(ReportCard.subjects))
        .filter(
            ReportCard.academic_year_id == academic_year_id,
            ReportCard.semester == semester,
            ReportCard.rombel_id == rombel_id,
        )
        .all()
    )
    averages = {
        card.id: card.average_score for card in cards if card.average_score is not None
    }
    active_count = (
        db.query(Student)
        .filter(Student.rombel_id == rombel_id, Student.is_active.is_(True))
        .count()
    )
    class_size = active_count or len(averages)
    result = {}
    for card in cards:
        override = (card.class_rank_override or "").strip()
        if override == "-":
            result[card.id] = (None, class_size)
            continue
        if override.isascii() and override.isdigit():
            result[card.id] = (int(override), class_size)
            continue
        average = averages.get(card.id)
        if average is None:
            result[card.id] = (None, class_size)
            continue
        rank = 1 + sum(1 for value in averages.values() if value > average)
        result[card.id] = (rank, class_size)
    return result


def resolve_headmaster_name(db: Session, card: ReportCard) -> str | None:
    """Snapshot first, then the headmaster active on the report date, then current."""
    if card.headmaster_name:
        return card.headmaster_name
    reference = card.report_date or local_today()
    headmaster = headmaster_for_date(db, reference)
    if not headmaster:
        headmaster = headmaster_for_date(db, local_today())
    if not headmaster:
        headmaster = current_headmaster(db)
    return headmaster.name if headmaster else None


def serialize_card_summary(card: ReportCard) -> dict:
    return {
        "card_id": card.id,
        "student_id": card.student_id,
        "student_name": card.student_name,
        "nisn": card.nisn,
        "rombel_name": card.rombel_name,
        "status": card.status,
        "average_score": card.average_score,
        "subject_count": card.subject_count,
        "updated_at": card.updated_at,
    }


def format_date(value: date | None) -> str:
    return value.strftime("%d/%m/%Y") if value else "-"


def format_score(value: float | None) -> str:
    return f"{float(value):.2f}" if value is not None else ""


def semester_label(semester: Semester) -> str:
    return "Ganjil" if semester == Semester.GANJIL else "Genap"


def _styles() -> dict[str, ParagraphStyle]:
    register_report_card_fonts()
    base = getSampleStyleSheet()
    return {
        "school": ParagraphStyle(
            "school",
            parent=base["Normal"],
            fontName=CAMBRIA_BOLD_FONT,
            fontSize=16,
            leading=14,
            alignment=1,
        ),
        "school_info": ParagraphStyle(
            "school_info",
            parent=base["Normal"],
            fontName=CAMBRIA_FONT,
            fontSize=7.5,
            leading=9.5,
            alignment=1,
        ),
        "title": ParagraphStyle(
            "title",
            parent=base["Normal"],
            fontName=CAMBRIA_BOLD_FONT,
            fontSize=13,
            leading=16,
            alignment=1,
            spaceBefore=4,
            spaceAfter=2,
        ),
        "subtitle": ParagraphStyle(
            "subtitle",
            parent=base["Normal"],
            fontName=CAMBRIA_FONT,
            fontSize=8,
            leading=10,
            alignment=1,
        ),
        "cell": ParagraphStyle(
            "cell",
            parent=base["Normal"],
            fontName=CAMBRIA_FONT,
            fontSize=7,
            leading=8.5,
        ),
        "desc": ParagraphStyle(
            "desc",
            parent=base["Normal"],
            fontName=CAMBRIA_FONT,
            fontSize=6.8,
            leading=8.2,
        ),
        "table_header": ParagraphStyle(
            "table_header",
            parent=base["Normal"],
            fontName=CAMBRIA_BOLD_FONT,
            fontSize=GRADE_TABLE_HEADER_FONT_SIZE,
            leading=8.2,
            alignment=1,
            textColor=colors.white,
            splitLongWords=1,
        ),
        "label": ParagraphStyle(
            "label",
            parent=base["Normal"],
            fontName=CAMBRIA_FONT,
            fontSize=8,
            leading=10,
        ),
        "section": ParagraphStyle(
            "section",
            parent=base["Normal"],
            fontName=CAMBRIA_BOLD_FONT,
            fontSize=8.5,
            leading=11,
            spaceBefore=4,
            spaceAfter=2,
        ),
        "signature": ParagraphStyle(
            "signature",
            parent=base["Normal"],
            fontName=CAMBRIA_FONT,
            fontSize=8,
            leading=11,
            alignment=1,
        ),
        "draft": ParagraphStyle(
            "draft",
            parent=base["Normal"],
            fontName=CAMBRIA_BOLD_FONT,
            fontSize=9,
            leading=11,
            alignment=2,
            textColor=colors.HexColor("#c0392b"),
        ),
    }


def _logo_flowable(branding: SchoolBranding) -> object:
    path = branding.logo_path
    if path and Path(path).is_file():
        try:
            return Image(str(path), width=22 * mm, height=22 * mm)
        except (OSError, ValueError):
            pass
    return ""


def _identity_table(card: ReportCard, year_name: str) -> Table:
    rows = [
        ["Nama Siswa", card.student_name, "NISN", card.nisn or "-"],
        ["Kelas", card.rombel_name, "Semester", semester_label(card.semester)],
        ["Tahun Ajaran", year_name, "Tanggal Rapor", format_date(card.report_date)],
    ]
    table = Table(rows, colWidths=[28 * mm, 62 * mm, 28 * mm, 62 * mm])
    table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#d8deea")),
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f5f7fb")),
                ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#f5f7fb")),
                ("FONTNAME", (0, 0), (-1, -1), CAMBRIA_FONT),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    return table


def _grades_table(card: ReportCard, styles: dict[str, ParagraphStyle]) -> Table:
    if card.grading_mode == GradingMode.MERDEKA:
        headers = MERDEKA_GRADE_HEADERS
        widths = MERDEKA_GRADE_WIDTHS
    else:
        headers = K13_GRADE_HEADERS
        widths = K13_GRADE_WIDTHS
    header_cells = [
        Paragraph(escape(header), styles["table_header"]) for header in headers
    ]
    rows: list[list[object]] = [header_cells]
    if not card.subjects:
        empty = ["-", Paragraph("Belum ada nilai", styles["cell"])] + [""] * (
            len(headers) - 2
        )
        rows.append(empty)
    for index, subject in enumerate(card.subjects, start=1):
        description = Paragraph(escape(subject.description or ""), styles["desc"])
        name = Paragraph(escape(subject.subject_name), styles["cell"])
        if card.grading_mode == GradingMode.MERDEKA:
            rows.append(
                [
                    str(index),
                    name,
                    format_score(subject.final_score),
                    subject.predicate or "",
                    description,
                ]
            )
        else:
            rows.append(
                [
                    str(index),
                    name,
                    format_score(subject.knowledge_score),
                    format_score(subject.skills_score),
                    format_score(subject.final_score),
                    subject.predicate or "",
                    description,
                ]
            )
    table = Table(rows, colWidths=widths, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#315efb")),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#d8deea")),
                ("FONTNAME", (0, 0), (-1, -1), CAMBRIA_FONT),
                ("VALIGN", (0, 0), (-1, 0), "MIDDLE"),
                ("VALIGN", (0, 1), (-1, -1), "TOP"),
                (
                    "ROWBACKGROUNDS",
                    (0, 1),
                    (-1, -1),
                    [colors.white, colors.HexColor("#f8fafc")],
                ),
                (
                    "LEFTPADDING",
                    (0, 0),
                    (-1, -1),
                    GRADE_TABLE_CELL_PADDING,
                ),
                (
                    "RIGHTPADDING",
                    (0, 0),
                    (-1, -1),
                    GRADE_TABLE_CELL_PADDING,
                ),
                ("TOPPADDING", (0, 0), (-1, 0), 4),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 4),
                ("TOPPADDING", (0, 1), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 1), (-1, -1), 3),
            ]
        )
    )
    return table


def _attendance_table(card: ReportCard) -> Table:
    table = Table(
        [
            ["Sakit", "Izin", "Alpa"],
            [str(card.sick_days), str(card.permission_days), str(card.absent_days)],
        ],
        colWidths=[30 * mm, 30 * mm, 30 * mm],
        hAlign="LEFT",
    )
    table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#d8deea")),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f5f7fb")),
                ("FONTNAME", (0, 0), (-1, -1), CAMBRIA_FONT),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    return table


def _card_flowables(
    card: ReportCard,
    branding: SchoolBranding,
    headmaster_names: dict,
) -> list[object]:
    styles = _styles()
    address = ", ".join(part for part in (branding.address, branding.city) if part)
    info_lines = [f"<b>{escape(branding.name)}</b>"]
    if address:
        info_lines.append(escape(address))
    if branding.npsn:
        info_lines.append(f"NPSN: {escape(branding.npsn)}")
    header = Table(
        [
            [
                _logo_flowable(branding),
                Paragraph("<br/>".join(info_lines), styles["school_info"]),
            ]
        ],
        colWidths=[28 * mm, 152 * mm],
    )
    header.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), CAMBRIA_FONT),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (0, 0), (0, 0), "CENTER"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    year_name = card.academic_year.year_name if card.academic_year else "-"
    flowables: list[object] = [
        header,
        Spacer(1, 4 * mm),
        Paragraph("LAPORAN HASIL BELAJAR", styles["title"]),
        Paragraph(
            f"Tahun Ajaran {escape(year_name)} · Semester {semester_label(card.semester)}",
            styles["subtitle"],
        ),
        Spacer(1, 3 * mm),
    ]
    if card.status == ReportStatus.DRAFT:
        flowables.append(Paragraph("DRAFT", styles["draft"]))
    flowables.extend(
        [
            _identity_table(card, year_name),
            Spacer(1, 3 * mm),
            _grades_table(card, styles),
            Spacer(1, 3 * mm),
            Paragraph("Kehadiran", styles["section"]),
            _attendance_table(card),
            Spacer(1, 3 * mm),
            Paragraph("Catatan Wali Kelas", styles["section"]),
            Paragraph(escape(card.homeroom_notes or "-"), styles["cell"]),
            Spacer(1, 4 * mm),
        ]
    )
    place = branding.city or ""
    date_line = (
        f"{escape(place)}, {format_date(card.report_date)}"
        if place
        else format_date(card.report_date)
    )
    flowables.append(
        Paragraph(
            date_line,
            ParagraphStyle(
                "date",
                parent=styles["cell"],
                alignment=2,
                fontSize=8,
                leading=10,
            ),
        )
    )
    flowables.append(Spacer(1, 2 * mm))
    signature = Table(
        [
            [
                Paragraph(
                    "Mengetahui,<br/>Kepala Sekolah<br/><br/><br/>"
                    f"<u>{escape(headmaster_names.get(card.id, card.headmaster_name) or '-')}</u>",
                    styles["signature"],
                ),
                Paragraph(
                    "Wali Kelas<br/><br/><br/><br/>"
                    f"<u>{escape(card.homeroom_teacher_name or '-')}</u>",
                    styles["signature"],
                ),
                Paragraph(
                    "Orang Tua/Wali<br/><br/><br/><br/>"
                    f"<u>{escape(card.parent_name or '-')}</u>",
                    styles["signature"],
                ),
            ]
        ],
        colWidths=[60 * mm, 60 * mm, 60 * mm],
    )
    signature.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), CAMBRIA_FONT),
                # Top-align cells so every signer's name sits on the same
                # line even though the signer blocks have different heights
                # (e.g. the parent block has no NIP line).
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    flowables.append(signature)
    return flowables


BULAN_ID = (
    "Januari",
    "Februari",
    "Maret",
    "April",
    "Mei",
    "Juni",
    "Juli",
    "Agustus",
    "September",
    "Oktober",
    "November",
    "Desember",
)
KKM_HEADER_COLOR = colors.HexColor("#1e6f56")
KKM_RULE_COLOR = colors.HexColor("#0b5d7a")
KKM_GROUP_COLOR = colors.HexColor("#eef3f0")
KKM_TABLE_HEADER_COLOR = colors.HexColor("#e8f0ec")
KKM_BODY_FONT_SIZE = 7.2
KKM_BODY_LEADING = 8.5
KKM_GRADE_WIDTHS = (
    7 * mm,
    55 * mm,
    10 * mm,
    12 * mm,
    42 * mm,
    17 * mm,
    37 * mm,
)


def format_date_id(value: date | None) -> str:
    if not value:
        return "-"
    return f"{value.day} {BULAN_ID[value.month - 1]} {value.year}"


def _kkm_description(score, kkm) -> str:
    if score is None:
        return "-"
    if kkm is None:
        return ""
    score_value = float(score)
    kkm_value = float(kkm)
    if score_value > kkm_value:
        return "Melampaui KKM"
    if score_value == kkm_value:
        return "Telah Mencapai KKM"
    return "Belum Mencapai KKM"


def _kkm_styles() -> dict[str, ParagraphStyle]:
    styles = _styles()
    base = getSampleStyleSheet()
    styles.update(
        {
            "kkm_school_info": ParagraphStyle(
                "kkm_school_info",
                parent=base["Normal"],
                fontName=CAMBRIA_FONT,
                fontSize=8,
                leading=11,
                alignment=1,
            ),
            "kkm_title": ParagraphStyle(
                "kkm_title",
                parent=base["Normal"],
                fontName=CAMBRIA_BOLD_FONT,
                fontSize=11,
                leading=13,
                alignment=1,
                spaceBefore=2,
                spaceAfter=2,
            ),
            "kkm_label": ParagraphStyle(
                "kkm_label",
                parent=base["Normal"],
                fontName=CAMBRIA_FONT,
                fontSize=8,
                leading=10,
            ),
            "kkm_cell": ParagraphStyle(
                "kkm_cell",
                parent=base["Normal"],
                fontName=CAMBRIA_FONT,
                fontSize=KKM_BODY_FONT_SIZE,
                leading=KKM_BODY_LEADING,
            ),
            "kkm_desc": ParagraphStyle(
                "kkm_desc",
                parent=base["Normal"],
                fontName=CAMBRIA_FONT,
                fontSize=KKM_BODY_FONT_SIZE,
                leading=KKM_BODY_LEADING,
                splitLongWords=1,
            ),
            "kkm_score_words": ParagraphStyle(
                "kkm_score_words",
                parent=base["Normal"],
                fontName=CAMBRIA_FONT,
                fontSize=KKM_BODY_FONT_SIZE,
                leading=KKM_BODY_LEADING,
                alignment=1,
                splitLongWords=1,
            ),
            "kkm_notes_label": ParagraphStyle(
                "kkm_notes_label",
                parent=base["Normal"],
                fontName=CAMBRIA_BOLD_FONT,
                fontSize=8.5,
                leading=10.5,
            ),
            "kkm_notes_body": ParagraphStyle(
                "kkm_notes_body",
                parent=base["Normal"],
                fontName=CAMBRIA_BOLD_FONT,
                fontSize=10,
                leading=12.5,
                splitLongWords=1,
            ),
            "kkm_th": ParagraphStyle(
                "kkm_th",
                parent=base["Normal"],
                fontName=CAMBRIA_BOLD_FONT,
                fontSize=KKM_BODY_FONT_SIZE,
                leading=KKM_BODY_LEADING,
                alignment=1,
                textColor=colors.white,
                splitLongWords=1,
            ),
            "kkm_th_dark": ParagraphStyle(
                "kkm_th_dark",
                parent=base["Normal"],
                fontName=CAMBRIA_BOLD_FONT,
                fontSize=KKM_BODY_FONT_SIZE,
                leading=KKM_BODY_LEADING,
                alignment=1,
                textColor=colors.HexColor("#172033"),
                splitLongWords=1,
            ),
            "kkm_group": ParagraphStyle(
                "kkm_group",
                parent=base["Normal"],
                fontName=CAMBRIA_BOLD_FONT,
                fontSize=KKM_BODY_FONT_SIZE,
                leading=KKM_BODY_LEADING,
            ),
            "kkm_right": ParagraphStyle(
                "kkm_right",
                parent=base["Normal"],
                fontName=CAMBRIA_FONT,
                fontSize=8,
                leading=11,
                alignment=2,
            ),
            "kkm_signature": ParagraphStyle(
                "kkm_signature",
                parent=base["Normal"],
                fontName=CAMBRIA_FONT,
                fontSize=8,
                leading=11,
                alignment=1,
            ),
        }
    )
    return styles


def _kkm_header(
    branding: SchoolBranding, styles: dict[str, ParagraphStyle]
) -> object:
    lines = []
    if branding.foundation_name:
        lines.append(f"<b>{escape(branding.foundation_name)}</b>")
    lines.append(f'<font size="12"><b>{escape(branding.name)}</b></font>')
    lines.append(
        "Status Terakreditasi "
        f"{escape(branding.accreditation_status or '-')} , Nomor: "
        f"{escape(branding.accreditation_number or '-')}"
    )
    lines.append(escape(branding.address or "-"))
    lines.append(
        f"Website: {escape(branding.website or '-')} | "
        f"E-mail: {escape(branding.email or '-')} | "
        f"Telp. (HP): {escape(branding.phone or '-')}"
    )
    text = Paragraph("<br/>".join(lines), styles["kkm_school_info"])
    logo = _logo_flowable(branding)
    if not logo:
        return text
    header = Table([[logo, text]], colWidths=[24 * mm, 156 * mm])
    header.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), CAMBRIA_FONT),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (0, 0), (0, 0), "CENTER"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    return header


def _kkm_identity(
    card: ReportCard, year_name: str, styles: dict[str, ParagraphStyle]
) -> Table:
    nis = card.nis or "-"
    nisn = card.nisn or "-"
    class_name = card.class_level or card.rombel_name
    rows = [
        [
            Paragraph("Nama Siswa", styles["kkm_label"]),
            Paragraph(f": {escape(card.student_name)}", styles["kkm_cell"]),
            Paragraph("Kelas", styles["kkm_label"]),
            Paragraph(f": {escape(class_name)}", styles["kkm_cell"]),
        ],
        [
            Paragraph("NIS / NISN", styles["kkm_label"]),
            Paragraph(f": {escape(nis)} / {escape(nisn)}", styles["kkm_cell"]),
            Paragraph("Tahun Pelajaran", styles["kkm_label"]),
            Paragraph(f": {escape(year_name)}", styles["kkm_cell"]),
        ],
    ]
    table = Table(rows, colWidths=[28 * mm, 62 * mm, 30 * mm, 60 * mm])
    table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), CAMBRIA_FONT),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 2),
                ("TOPPADDING", (0, 0), (-1, -1), 1),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ]
        )
    )
    return table


def _kkm_subject_row(
    number: str, subject: ReportCardSubject, styles: dict[str, ParagraphStyle]
) -> list[object]:
    kkm = format_number_id(subject.kkm) if subject.kkm is not None else "-"
    final = (
        format_number_id(subject.final_score)
        if subject.final_score is not None
        else "-"
    )
    words = (
        score_to_words(subject.final_score) if subject.final_score is not None else "-"
    )
    description = subject.description or _kkm_description(
        subject.final_score, subject.kkm
    )
    return [
        number,
        Paragraph(escape(subject.subject_name), styles["kkm_cell"]),
        kkm,
        final,
        Paragraph(escape(words), styles["kkm_score_words"]),
        subject.predicate or "-",
        Paragraph(escape(description), styles["kkm_desc"]),
    ]


def _kkm_group_label(category: str) -> str:
    if category == "PILIHAN":
        return "Pilihan **)"
    return "Mulok ***)"


def _kkm_grades_table(card: ReportCard, styles: dict[str, ParagraphStyle]) -> Table:
    header_one = [
        Paragraph("NO", styles["kkm_th"]),
        Paragraph("MATA PELAJARAN", styles["kkm_th"]),
        Paragraph("KKM", styles["kkm_th"]),
        Paragraph("NILAI", styles["kkm_th"]),
        "",
        Paragraph("PREDIKAT", styles["kkm_th"]),
        Paragraph("DESKRIPSI CAPAIAN", styles["kkm_th"]),
    ]
    header_two = [
        "",
        "",
        "",
        Paragraph("ANGKA", styles["kkm_th"]),
        Paragraph("HURUF", styles["kkm_th"]),
        "",
        "",
    ]
    rows: list[list[object]] = [header_one, header_two]
    spans = [
        ("SPAN", (0, 0), (0, 1)),
        ("SPAN", (1, 0), (1, 1)),
        ("SPAN", (2, 0), (2, 1)),
        ("SPAN", (3, 0), (4, 0)),
        ("SPAN", (5, 0), (5, 1)),
        ("SPAN", (6, 0), (6, 1)),
    ]
    group_rows: list[int] = []
    core = [
        subject for subject in card.subjects if (subject.category or "WAJIB") == "WAJIB"
    ]
    groups = []
    for category in ("PILIHAN", "MULOK"):
        items = [
            subject
            for subject in card.subjects
            if (subject.category or "WAJIB") == category
        ]
        if items:
            groups.append(
                (
                    category,
                    sorted(
                        items, key=lambda item: (item.sort_order, item.subject_name)
                    ),
                )
            )
    number = 1
    for subject in sorted(core, key=lambda item: (item.sort_order, item.subject_name)):
        rows.append(_kkm_subject_row(str(number), subject, styles))
        number += 1
    for category, items in groups:
        group_row_index = len(rows)
        rows.append(
            [
                str(number),
                Paragraph(_kkm_group_label(category), styles["kkm_group"]),
                "",
                "",
                "",
                "",
                "",
            ]
        )
        spans.append(("SPAN", (1, group_row_index), (6, group_row_index)))
        group_rows.append(group_row_index)
        number += 1
        for index, subject in enumerate(items):
            rows.append(_kkm_subject_row(f"{chr(97 + index)}.", subject, styles))
    if not core and not groups:
        rows.append(
            [
                "-",
                Paragraph("Belum ada nilai", styles["kkm_cell"]),
                "-",
                "-",
                "-",
                "-",
                "-",
            ]
        )
    table = Table(rows, colWidths=KKM_GRADE_WIDTHS, repeatRows=2)
    style_commands = [
        ("BACKGROUND", (0, 0), (-1, 1), KKM_HEADER_COLOR),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#cfd9d4")),
        ("VALIGN", (0, 0), (-1, 1), "MIDDLE"),
        ("VALIGN", (0, 2), (-1, -1), "TOP"),
        ("ALIGN", (0, 2), (0, -1), "CENTER"),
        ("ALIGN", (2, 2), (5, -1), "CENTER"),
        ("FONTNAME", (0, 0), (-1, -1), CAMBRIA_FONT),
        ("FONTSIZE", (0, 0), (-1, -1), KKM_BODY_FONT_SIZE),
        ("LEFTPADDING", (0, 0), (-1, -1), 2.5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2.5),
        ("TOPPADDING", (0, 0), (-1, -1), 1.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
    ]
    for row_index in group_rows:
        style_commands.append(
            ("BACKGROUND", (0, row_index), (-1, row_index), KKM_GROUP_COLOR)
        )
    style_commands.extend(spans)
    table.setStyle(TableStyle(style_commands))
    return table


def _kkm_summary(
    card: ReportCard, rank_info: dict, styles: dict[str, ParagraphStyle]
) -> Table:
    total = card.total_score
    average = card.average_score
    rank, class_size = rank_info.get(card.id, (None, None))
    rows = [
        [
            Paragraph("<b>JUMLAH NILAI</b>", styles["kkm_cell"]),
            Paragraph(format_number_id(total), styles["kkm_cell"]),
            Paragraph(score_to_words(total), styles["kkm_cell"]),
        ],
        [
            Paragraph("<b>RATA-RATA</b>", styles["kkm_cell"]),
            Paragraph(format_number_id(average), styles["kkm_cell"]),
            Paragraph(
                decimal_to_words_id(average) if average is not None else "-",
                styles["kkm_cell"],
            ),
        ],
        [
            Paragraph(
                f"Peringkat Kelas ke: {rank if rank is not None else '-'} "
                f"dari {class_size if class_size is not None else '-'} Siswa",
                styles["kkm_cell"],
            ),
            "",
            "",
        ],
    ]
    table = Table(rows, colWidths=[30 * mm, 20 * mm, 130 * mm])
    table.setStyle(
        TableStyle(
            [
                ("SPAN", (0, 2), (-1, 2)),
                ("BACKGROUND", (0, 0), (-1, 2), colors.HexColor("#f7faf8")),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#cfd9d4")),
                ("FONTNAME", (0, 0), (-1, -1), CAMBRIA_FONT),
                ("FONTSIZE", (0, 0), (-1, -1), KKM_BODY_FONT_SIZE),
                ("LEFTPADDING", (0, 0), (-1, -1), 3),
                ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                ("TOPPADDING", (0, 0), (-1, -1), 1.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
            ]
        )
    )
    return table


def _kkm_extracurricular_table(
    card: ReportCard, styles: dict[str, ParagraphStyle]
) -> Table:
    rows: list[list[object]] = [
        [
            Paragraph("NO", styles["kkm_th_dark"]),
            Paragraph("KEGIATAN EKSTRAKURIKULER", styles["kkm_th_dark"]),
            Paragraph("NILAI", styles["kkm_th_dark"]),
            Paragraph("KETERANGAN", styles["kkm_th_dark"]),
        ]
    ]
    if card.extracurriculars:
        for index, item in enumerate(card.extracurriculars, start=1):
            rows.append(
                [
                    str(index),
                    Paragraph(escape(item.name), styles["kkm_cell"]),
                    item.score or "-",
                    Paragraph(escape(item.description or "-"), styles["kkm_cell"]),
                ]
            )
    else:
        rows.append(["-", "Tidak ada data", "-", "-"])
    table = Table(rows, colWidths=[10 * mm, 70 * mm, 20 * mm, 80 * mm])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), KKM_TABLE_HEADER_COLOR),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#cfd9d4")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ALIGN", (0, 1), (0, -1), "CENTER"),
                ("ALIGN", (2, 1), (2, -1), "CENTER"),
                ("FONTNAME", (0, 0), (-1, -1), CAMBRIA_FONT),
                ("FONTSIZE", (0, 0), (-1, -1), KKM_BODY_FONT_SIZE),
                ("LEFTPADDING", (0, 0), (-1, -1), 2.5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 2.5),
                ("TOPPADDING", (0, 0), (-1, -1), 1.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
            ]
        )
    )
    return table


def _kkm_personality_attendance(
    card: ReportCard, styles: dict[str, ParagraphStyle]
) -> Table:
    personality_rows = [
        [
            Paragraph("NO", styles["kkm_th_dark"]),
            Paragraph("ASPEK KEPRIBADIAN", styles["kkm_th_dark"]),
            Paragraph("NILAI", styles["kkm_th_dark"]),
        ],
        ["1", "Kelakuan", card.behavior_score or "-"],
        ["2", "Kerajinan", card.diligence_score or "-"],
        ["3", "Kerapian", card.neatness_score or "-"],
    ]
    personality = Table(
        personality_rows, colWidths=[10 * mm, 55 * mm, 23 * mm], hAlign="LEFT"
    )
    personality.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), KKM_TABLE_HEADER_COLOR),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#cfd9d4")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ALIGN", (0, 1), (0, -1), "CENTER"),
                ("ALIGN", (2, 1), (2, -1), "CENTER"),
                ("FONTNAME", (0, 0), (-1, -1), CAMBRIA_FONT),
                ("FONTSIZE", (0, 0), (-1, -1), KKM_BODY_FONT_SIZE),
                ("LEFTPADDING", (0, 0), (-1, -1), 2.5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 2.5),
                ("TOPPADDING", (0, 0), (-1, -1), 1.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
            ]
        )
    )
    attendance_rows = [
        [
            Paragraph("NO", styles["kkm_th_dark"]),
            Paragraph("KETIDAKHADIRAN / ABSENSI", styles["kkm_th_dark"]),
            Paragraph("JUMLAH", styles["kkm_th_dark"]),
        ],
        ["1", "Sakit", str(card.sick_days)],
        ["2", "Izin", str(card.permission_days)],
        ["3", "Tanpa Keterangan", str(card.absent_days)],
    ]
    attendance = Table(
        attendance_rows, colWidths=[10 * mm, 55 * mm, 23 * mm], hAlign="LEFT"
    )
    attendance.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), KKM_TABLE_HEADER_COLOR),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#cfd9d4")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ALIGN", (0, 1), (0, -1), "CENTER"),
                ("ALIGN", (2, 1), (2, -1), "CENTER"),
                ("FONTNAME", (0, 0), (-1, -1), CAMBRIA_FONT),
                ("FONTSIZE", (0, 0), (-1, -1), KKM_BODY_FONT_SIZE),
                ("LEFTPADDING", (0, 0), (-1, -1), 2.5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 2.5),
                ("TOPPADDING", (0, 0), (-1, -1), 1.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
            ]
        )
    )
    outer = Table([[personality, attendance]], colWidths=[90 * mm, 90 * mm])
    outer.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), CAMBRIA_FONT),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    return outer


def _kkm_page_two(
    card: ReportCard,
    branding: SchoolBranding,
    headmaster_name: str | None,
    styles: dict[str, ParagraphStyle],
) -> list[object]:
    notes_label = Paragraph("CATATAN WALI KELAS", styles["kkm_notes_label"])
    notes_body = Paragraph(
        escape(card.homeroom_notes or "-"),
        styles["kkm_notes_body"],
    )
    notes_box = Table([[notes_label], [notes_body]], colWidths=[180 * mm])
    notes_box.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), CAMBRIA_FONT),
                ("BOX", (0, 0), (-1, -1), 0.35, colors.HexColor("#cfd9d4")),
                ("LINEBEFORE", (0, 0), (0, -1), 3, KKM_HEADER_COLOR),
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f7faf8")),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, 0), 4),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 1),
                ("TOPPADDING", (0, 1), (-1, 1), 1),
                ("BOTTOMPADDING", (0, 1), (-1, 1), 4),
            ]
        )
    )
    place = card.report_place or branding.report_place or branding.city or "-"
    date_line = Paragraph(
        f"Diberikan di : {escape(place)}<br/>"
        f"Tanggal : {format_date_id(card.report_date)}",
        styles["kkm_right"],
    )
    headmaster_display = headmaster_name or "-"
    signature = Table(
        [
            [
                Paragraph(
                    "Mengetahui,<br/>Orang Tua/Wali<br/><br/><br/><br/>"
                    f"<u>{escape(card.parent_name or '-')}</u>",
                    styles["kkm_signature"],
                ),
                Paragraph(
                    "Mengetahui,<br/>Kepala Sekolah<br/><br/><br/><br/>"
                    f"<u>{escape(headmaster_display)}</u><br/>"
                    f"NIP. {escape(card.headmaster_nip or '-')}",
                    styles["kkm_signature"],
                ),
                Paragraph(
                    "Wali Kelas<br/><br/><br/><br/><br/>"
                    f"<u>{escape(card.homeroom_teacher_name or '-')}</u><br/>"
                    f"NIP. {escape(card.homeroom_teacher_nip or '-')}",
                    styles["kkm_signature"],
                ),
            ]
        ],
        colWidths=[60 * mm, 60 * mm, 60 * mm],
    )
    signature.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), CAMBRIA_FONT),
                # Top-align cells so every signer's name sits on the same
                # line even though the signer blocks have different heights
                # (e.g. the parent block has no NIP line).
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    return [
        notes_box,
        Spacer(1, 2 * mm),
        date_line,
        Spacer(1, 3 * mm),
        signature,
    ]


def _kkm_card_flowables(
    card: ReportCard,
    branding: SchoolBranding,
    headmaster_names: dict,
    rank_info: dict,
) -> list[object]:
    styles = _kkm_styles()
    year_name = card.academic_year.year_name if card.academic_year else "-"
    headmaster_name = headmaster_names.get(card.id, card.headmaster_name)
    flowables: list[object] = [
        _kkm_header(branding, styles),
        HRFlowable(
            width="100%",
            thickness=1.6,
            color=KKM_RULE_COLOR,
            spaceBefore=1.5,
            spaceAfter=2.5,
        ),
        HRFlowable(
            width="100%",
            thickness=0.5,
            color=KKM_RULE_COLOR,
            spaceBefore=0,
            spaceAfter=2,
        ),
        Paragraph(
            f"LAPORAN HASIL BELAJAR SEMESTER {semester_label(card.semester).upper()}",
            styles["kkm_title"],
        ),
        _kkm_identity(card, year_name, styles),
        Spacer(1, 2 * mm),
        _kkm_grades_table(card, styles),
        Spacer(1, 1.5 * mm),
        _kkm_summary(card, rank_info, styles),
        Spacer(1, 2 * mm),
        _kkm_extracurricular_table(card, styles),
        Spacer(1, 2 * mm),
        _kkm_personality_attendance(card, styles),
        Spacer(1, 2 * mm),
    ]
    flowables.extend(_kkm_page_two(card, branding, headmaster_name, styles))
    return flowables


def _build_report_card_pdf(
    cards: list[ReportCard],
    branding: SchoolBranding,
    headmaster_names: dict,
    rank_info: dict,
    paper: ReportPaper,
) -> bytes:
    register_report_card_fonts()
    output = BytesIO()
    document = SimpleDocTemplate(
        output,
        pagesize=paper.pagesize,
        title="Rapor Siswa",
        initialFontName=CAMBRIA_FONT,
        initialFontSize=10,
        initialLeading=12,
        **paper.margins,
    )
    flowables: list[object] = []
    for index, card in enumerate(cards):
        if index:
            flowables.append(PageBreak())
        if card.grading_mode == GradingMode.KKM:
            flowables.extend(
                _kkm_card_flowables(card, branding, headmaster_names, rank_info)
            )
        else:
            flowables.extend(_card_flowables(card, branding, headmaster_names))
    document.build(flowables)
    return output.getvalue()


def create_report_card_pdf(
    cards: list[ReportCard],
    branding: SchoolBranding,
    headmaster_names: dict | None = None,
    rank_info: dict | None = None,
    *,
    paper: ReportPaper | None = None,
) -> bytes:
    headmaster_names = headmaster_names or {}
    rank_info = rank_info or {}
    if not cards:
        return b""

    # The paper configuration is explicit. There is no silent A4 -> F4
    # fallback: a long report can span pages until the admin picks a larger
    # paper size in the report-card paper settings.
    return _build_report_card_pdf(
        cards,
        branding,
        headmaster_names,
        rank_info,
        paper or DEFAULT_REPORT_PAPER,
    )
