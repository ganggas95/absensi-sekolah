"""Single source of truth for composed report-card grades.

Raw evidence lives in session daily grades, teacher-entered Mid/UAS components
and KBM attendance.  Nothing in this module trusts a manually typed final score
once a term has an active composition scheme.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from uuid import UUID

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import (
    AcademicTerm,
    AssessmentComponent,
    AssessmentScheme,
    AssessmentScore,
    AttendanceSession,
    AttendanceStatus,
    DailyAttendance,
    ReportCard,
    ReportCardSubject,
    ReportStatus,
    ScheduleEvent,
    ScheduleEventType,
    Semester,
    SessionDailyGrade,
    Student,
    Subject,
    User,
    Rombel,
)

TWO_PLACES = Decimal("0.01")
ATTENDANCE_WEIGHTS = {
    AttendanceStatus.HADIR: Decimal("1"),
    AttendanceStatus.TERLAMBAT: Decimal("0.5"),
    AttendanceStatus.IZIN: Decimal("1"),
    AttendanceStatus.SAKIT: Decimal("1"),
    AttendanceStatus.ALPA: Decimal("0"),
}


def _dec(value) -> Decimal | None:
    if value is None:
        return None
    return Decimal(str(value))


def round_score(value: Decimal | float | None) -> float | None:
    if value is None:
        return None
    return float(_dec(value).quantize(TWO_PLACES, rounding=ROUND_HALF_UP))


def get_term(db: Session, term_id: UUID) -> AcademicTerm | None:
    return db.get(AcademicTerm, term_id)


def find_term(
    db: Session, academic_year_id: UUID, semester: Semester
) -> AcademicTerm | None:
    return (
        db.query(AcademicTerm)
        .filter(
            AcademicTerm.academic_year_id == academic_year_id,
            AcademicTerm.semester == semester,
        )
        .one_or_none()
    )


def term_for_date(db: Session, on_date: date) -> AcademicTerm | None:
    return (
        db.query(AcademicTerm)
        .filter(
            AcademicTerm.start_date <= on_date,
            AcademicTerm.end_date >= on_date,
        )
        .order_by(AcademicTerm.start_date)
        .first()
    )


def active_scheme(db: Session, term: AcademicTerm | None) -> AssessmentScheme | None:
    if term is None:
        return None
    return (
        db.query(AssessmentScheme)
        .filter(
            AssessmentScheme.term_id == term.id,
            AssessmentScheme.is_active.is_(True),
        )
        .order_by(AssessmentScheme.version.desc())
        .first()
    )


def scheme_weights(scheme: AssessmentScheme) -> dict[str, int]:
    return {
        "daily": scheme.daily_weight if scheme.include_daily else 0,
        "mid": scheme.mid_weight if scheme.include_mid else 0,
        "exam": scheme.exam_weight if scheme.include_exam else 0,
        "attendance": scheme.attendance_weight if scheme.include_attendance else 0,
    }


def normalized_weights(scheme: AssessmentScheme) -> dict[str, float]:
    weights = scheme_weights(scheme)
    total = sum(weights.values())
    if total <= 0:
        return {key: 0.0 for key in weights}
    return {key: round(value * 100 / total, 2) for key, value in weights.items()}


@dataclass
class ComponentContext:
    daily: dict[tuple[UUID, UUID], dict] = field(default_factory=dict)
    mid: dict[tuple[UUID, UUID], dict] = field(default_factory=dict)
    exam: dict[tuple[UUID, UUID], dict] = field(default_factory=dict)
    attendance: dict[tuple[UUID, UUID], dict] = field(default_factory=dict)


def _filter(query, columns: dict, filters: dict):
    for column, values in filters.items():
        if values is not None:
            query = query.filter(columns[column].in_(values))
    return query


def load_component_context(
    db: Session,
    term: AcademicTerm,
    *,
    student_ids: list[UUID] | None = None,
    subject_ids: list[UUID] | None = None,
) -> ComponentContext:
    """Load all raw evidence for a term in a small number of grouped queries."""

    sid = set(student_ids) if student_ids is not None else None
    subid = set(subject_ids) if subject_ids is not None else None
    context = ComponentContext()

    daily_query = (
        db.query(
            SessionDailyGrade.student_id,
            ScheduleEvent.subject_id,
            func.avg(SessionDailyGrade.knowledge_score),
            func.avg(SessionDailyGrade.skills_score),
            func.count(SessionDailyGrade.knowledge_score),
            func.count(SessionDailyGrade.skills_score),
        )
        .select_from(SessionDailyGrade)
        .join(AttendanceSession, AttendanceSession.id == SessionDailyGrade.session_id)
        .join(ScheduleEvent, ScheduleEvent.id == AttendanceSession.schedule_event_id)
        .filter(
            ScheduleEvent.event_type == ScheduleEventType.KBM,
            ScheduleEvent.academic_year_id == term.academic_year_id,
            AttendanceSession.session_date >= term.start_date,
            AttendanceSession.session_date <= term.end_date,
        )
    )
    if sid is not None:
        daily_query = daily_query.filter(SessionDailyGrade.student_id.in_(sid))
    if subid is not None:
        daily_query = daily_query.filter(ScheduleEvent.subject_id.in_(subid))
    daily_rows = daily_query.group_by(
        SessionDailyGrade.student_id, ScheduleEvent.subject_id
    ).all()
    for student_id, subject_id, knowledge, skills, pk, sk in daily_rows:
        context.daily[(student_id, subject_id)] = {
            "knowledge": _dec(knowledge),
            "skills": _dec(skills),
            "knowledge_count": int(pk or 0),
            "skills_count": int(sk or 0),
        }

    for component, target in (
        (AssessmentComponent.MID_SEMESTER.value, context.mid),
        (AssessmentComponent.SEMESTER.value, context.exam),
    ):
        query = db.query(AssessmentScore).filter(
            AssessmentScore.term_id == term.id,
            AssessmentScore.component == component,
        )
        if sid is not None:
            query = query.filter(AssessmentScore.student_id.in_(sid))
        if subid is not None:
            query = query.filter(AssessmentScore.subject_id.in_(subid))
        for row in query.all():
            target[(row.student_id, row.subject_id)] = {
                "knowledge": _dec(row.knowledge_score),
                "skills": _dec(row.skills_score),
            }

    attendance_query = (
        db.query(
            DailyAttendance.student_id,
            ScheduleEvent.subject_id,
            DailyAttendance.status,
            func.count(DailyAttendance.id),
        )
        .select_from(DailyAttendance)
        .join(ScheduleEvent, ScheduleEvent.id == DailyAttendance.schedule_event_id)
        .filter(
            ScheduleEvent.event_type == ScheduleEventType.KBM,
            ScheduleEvent.academic_year_id == term.academic_year_id,
            DailyAttendance.date >= term.start_date,
            DailyAttendance.date <= term.end_date,
        )
    )
    if sid is not None:
        attendance_query = attendance_query.filter(DailyAttendance.student_id.in_(sid))
    if subid is not None:
        attendance_query = attendance_query.filter(ScheduleEvent.subject_id.in_(subid))
    for student_id, subject_id, status, count in attendance_query.group_by(
        DailyAttendance.student_id, ScheduleEvent.subject_id, DailyAttendance.status
    ).all():
        entry = context.attendance.setdefault(
            (student_id, subject_id),
            {
                "HADIR": 0,
                "TERLAMBAT": 0,
                "IZIN": 0,
                "SAKIT": 0,
                "ALPA": 0,
            },
        )
        key = status.value if isinstance(status, AttendanceStatus) else str(status)
        entry[key] = int(count or 0)
    return context


def attendance_score(counts: dict | None) -> tuple[float | None, int]:
    if not counts:
        return None, 0
    normalized = {key: int(counts.get(key, 0)) for key in ATTENDANCE_WEIGHTS}
    total = sum(normalized.values())
    if total <= 0:
        return None, 0
    weighted = sum(
        Decimal(value) * ATTENDANCE_WEIGHTS[AttendanceStatus(key)]
        for key, value in normalized.items()
    )
    return round_score(weighted * Decimal("100") / Decimal(total)), total


def _source_average(entry: dict | None, key: str) -> tuple[float | None, int]:
    if not entry:
        return None, 0
    value = entry.get(key)
    count = int(entry.get("knowledge_count" if key == "knowledge" else "skills_count", 0))
    return round_score(value), count


def calculate_grade(
    scheme: AssessmentScheme,
    *,
    daily: dict | None,
    mid: dict | None,
    exam: dict | None,
    attendance: dict | None,
) -> dict:
    """Calculate knowledge, skills, final score and an auditable breakdown."""

    weights = scheme_weights(scheme)
    total_weight = sum(weights.values())
    if total_weight <= 0:
        raise ValueError("Skema tidak memiliki bobot yang aktif")

    missing: list[str] = []
    academic_total = weights["daily"] + weights["mid"] + weights["exam"]
    if academic_total <= 0:
        raise ValueError("Skema harus memiliki sumber akademik")

    daily_p, daily_p_count = _source_average(daily, "knowledge")
    daily_k, daily_k_count = _source_average(daily, "skills")

    def weighted_track(dimension: str, field_name: str) -> float | None:
        parts: list[tuple[int, float]] = []
        for source, weight, value, label, count in (
            ("daily", weights["daily"], daily_p if dimension == "P" else daily_k,
             "Nilai Harian Pengetahuan" if dimension == "P" else "Nilai Harian Keterampilan",
             daily_p_count if dimension == "P" else daily_k_count),
            ("mid", weights["mid"],
             round_score((mid or {}).get("knowledge")) if dimension == "P" else round_score((mid or {}).get("skills")),
             "Nilai Mid Semester Pengetahuan" if dimension == "P" else "Nilai Mid Semester Keterampilan",
             1 if (mid or {}).get("knowledge") is not None and dimension == "P" else (1 if (mid or {}).get("skills") is not None and dimension == "K" else 0)),
            ("exam", weights["exam"],
             round_score((exam or {}).get("knowledge")) if dimension == "P" else round_score((exam or {}).get("skills")),
             "Nilai Ujian Semester Pengetahuan" if dimension == "P" else "Nilai Ujian Semester Keterampilan",
             1 if (exam or {}).get("knowledge") is not None and dimension == "P" else (1 if (exam or {}).get("skills") is not None and dimension == "K" else 0)),
        ):
            if weight <= 0:
                continue
            if value is None:
                missing.append(label)
                return None
            parts.append((weight, value))
        denominator = sum(weight for weight, _ in parts)
        if denominator <= 0 or not parts:
            return None
        value = sum(Decimal(weight) * _dec(score) for weight, score in parts) / Decimal(denominator)
        return round_score(value)

    knowledge = weighted_track("P", "knowledge")
    skills = weighted_track("K", "skills")
    academic = None
    if knowledge is not None and skills is not None:
        academic = round_score((_dec(knowledge) + _dec(skills)) / Decimal("2"))

    a_score, a_total = attendance_score(attendance)
    if weights["attendance"] > 0:
        if a_score is None:
            missing.append("Nilai Absensi (belum ada catatan kehadiran)")
        elif a_score == 0:
            # zero is a valid attendance score; it is only missing without records
            pass

    final_score = None
    if knowledge is not None and skills is not None and academic is not None:
        if weights["attendance"] > 0:
            if a_score is not None:
                final_score = round_score(
                    (
                        Decimal(academic_total) * _dec(academic)
                        + Decimal(weights["attendance"]) * _dec(a_score)
                    )
                    / Decimal(academic_total + weights["attendance"])
                )
        else:
            final_score = academic

    breakdown = {
        "version": scheme.version,
        "scheme_id": str(scheme.id),
        "weights": weights,
        "normalized_weights": normalized_weights(scheme),
        "daily": {
            "knowledge": daily_p,
            "skills": daily_k,
            "knowledge_count": daily_p_count,
            "skills_count": daily_k_count,
        },
        "mid": {
            "knowledge": round_score((mid or {}).get("knowledge")),
            "skills": round_score((mid or {}).get("skills")),
        },
        "exam": {
            "knowledge": round_score((exam or {}).get("knowledge")),
            "skills": round_score((exam or {}).get("skills")),
        },
        "attendance": {
            "score": a_score,
            "recorded_sessions": a_total,
            "counts": attendance or {},
        },
        "knowledge": knowledge,
        "skills": skills,
        "academic": academic,
        "final": final_score,
        "missing": sorted(set(missing)),
        "complete": final_score is not None,
    }
    return breakdown


def calculate_for_student_subject(
    context: ComponentContext,
    scheme: AssessmentScheme,
    student_id: UUID,
    subject_id: UUID,
) -> dict:
    key = (student_id, subject_id)
    return calculate_grade(
        scheme,
        daily=context.daily.get(key),
        mid=context.mid.get(key),
        exam=context.exam.get(key),
        attendance=context.attendance.get(key),
    )


def active_scheme_for_card(db: Session, card: ReportCard) -> tuple[AcademicTerm | None, AssessmentScheme | None]:
    term = find_term(db, card.academic_year_id, card.semester)
    return term, active_scheme(db, term)


def sync_card_for_active_scheme(
    db: Session, card: ReportCard, actor: User | None = None
) -> AssessmentScheme | None:
    """Refresh a DRAFT card from active components, preserving FINAL snapshots."""

    if card.status == ReportStatus.FINAL:
        term, scheme = active_scheme_for_card(db, card)
        return scheme
    term, scheme = active_scheme_for_card(db, card)
    if scheme is None:
        return None

    # Local import avoids a module cycle with the PDF/report service.
    from app.services.report_cards import (
        effective_subject_sort_order,
        get_expected_subjects,
        predicate_for,
    )

    student = db.get(Student, card.student_id)
    if student is None:
        return scheme
    expected = get_expected_subjects(db, card.academic_year_id, card.rombel_id)
    existing = {row.subject_id: row for row in card.subjects}
    subjects: list[Subject] = list(expected)
    subject_ids = {subject.id for subject in subjects}
    for row in card.subjects:
        if row.subject_id not in subject_ids:
            subject = db.get(Subject, row.subject_id)
            if subject is not None:
                subjects.append(subject)
                subject_ids.add(subject.id)
    scored_subject_ids = {
        row[0]
        for row in db.query(AssessmentScore.subject_id)
        .filter(
            AssessmentScore.term_id == term.id,
            AssessmentScore.student_id == card.student_id,
        )
        .distinct()
        .all()
    }
    for subject_id in scored_subject_ids:
        if subject_id in subject_ids:
            continue
        subject = db.get(Subject, subject_id)
        if subject is not None:
            subjects.append(subject)
            subject_ids.add(subject.id)
    context = load_component_context(
        db, term, student_ids=[card.student_id], subject_ids=list(subject_ids)
    )
    now = datetime.now(timezone.utc)
    changed_any = False

    def same_score(stored, value) -> bool:
        if stored is None or value is None:
            return stored is None and value is None
        return float(stored) == float(value)

    for subject in subjects:
        result = calculate_for_student_subject(context, scheme, student.id, subject.id)
        row = existing.get(subject.id)
        previous_breakdown = row.grade_breakdown if row is not None else None
        if row is not None:
            if row.assessment_scheme_id is None and previous_breakdown is None:
                manual = {
                    "knowledge": round_score(row.knowledge_score),
                    "skills": round_score(row.skills_score),
                    "final": round_score(row.final_score),
                    "predicate": row.predicate,
                    "description": row.description,
                }
                if any(value is not None and value != "" for value in manual.values()):
                    result["legacy_manual"] = manual
                    result["legacy_manual_captured_at"] = now.isoformat()
            elif previous_breakdown and "legacy_manual" in previous_breakdown:
                result["legacy_manual"] = previous_breakdown["legacy_manual"]
                if "legacy_manual_captured_at" in previous_breakdown:
                    result["legacy_manual_captured_at"] = previous_breakdown[
                        "legacy_manual_captured_at"
                    ]
        kkm = row.kkm if row is not None else subject.default_kkm
        if kkm is None:
            kkm = subject.default_kkm
        interval_length = (
            row.interval_length if row is not None else subject.default_interval_length
        )
        if interval_length is None:
            interval_length = subject.default_interval_length
        predicate = (
            predicate_for(result["final"], kkm, interval_length)
            if result["final"] is not None
            else None
        )
        if row is None:
            row = ReportCardSubject(
                report_card=card,
                subject_id=subject.id,
                subject_name=subject.name,
                category=subject.category or "WAJIB",
                sort_order=effective_subject_sort_order(subject.sort_order),
                kkm=kkm,
                interval_length=interval_length,
                knowledge_score=result["knowledge"],
                skills_score=result["skills"],
                final_score=result["final"],
                predicate=predicate,
                assessment_scheme_id=scheme.id,
                grade_breakdown=result,
                created_at=now,
                updated_at=now,
            )
            card.subjects.append(row)
            changed_any = True
            continue
        changed = (
            row.subject_name != subject.name
            or row.category != (subject.category or "WAJIB")
            or row.sort_order != effective_subject_sort_order(subject.sort_order)
            or row.kkm != kkm
            or row.interval_length != interval_length
            or not same_score(row.knowledge_score, result["knowledge"])
            or not same_score(row.skills_score, result["skills"])
            or not same_score(row.final_score, result["final"])
            or row.predicate != predicate
            or row.assessment_scheme_id != scheme.id
            or row.grade_breakdown != result
        )
        if not changed:
            continue
        row.subject_name = subject.name
        row.category = subject.category or "WAJIB"
        row.sort_order = effective_subject_sort_order(subject.sort_order)
        row.kkm = kkm
        row.interval_length = interval_length
        row.knowledge_score = result["knowledge"]
        row.skills_score = result["skills"]
        row.final_score = result["final"]
        row.predicate = predicate
        row.assessment_scheme_id = scheme.id
        row.grade_breakdown = result
        row.updated_at = now
        changed_any = True
    if changed_any:
        card.updated_by = actor.id if actor is not None else card.updated_by
        card.updated_at = now
    db.flush()
    return scheme
