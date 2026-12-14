"""Per-academic-year E-Rapor settings and bulk DRAFT migration."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy.orm import Session, selectinload

from app.models import (
    AcademicYear,
    ERaporSettings,
    GradingMode,
    ReportCard,
    ReportStatus,
    User,
)
from app.services.report_cards import compute_final_score, settings_grading_mode
from app.services.report_paper import (
    ReportPaper,
    build_report_paper,
    paper_for_profile,
)
from app.services.school_profile import get_school_profile


@dataclass(frozen=True)
class ResolvedERaporSettings:
    row: ERaporSettings | None
    academic_year: AcademicYear
    paper: ReportPaper
    grading_mode: GradingMode

    @property
    def is_configured(self) -> bool:
        return self.row is not None


def active_academic_year(db: Session) -> AcademicYear:
    year = (
        db.query(AcademicYear)
        .filter(AcademicYear.is_active.is_(True))
        .order_by(AcademicYear.year_name.desc())
        .first()
    )
    if year is None:
        year = (
            db.query(AcademicYear)
            .order_by(AcademicYear.year_name.desc())
            .first()
        )
    if year is None:
        raise HTTPException(
            status_code=404, detail="Belum ada tahun ajaran. Tambahkan tahun ajaran dulu."
        )
    return year


def get_academic_year(db: Session, academic_year_id: UUID) -> AcademicYear:
    year = db.get(AcademicYear, academic_year_id)
    if year is None:
        raise HTTPException(status_code=404, detail="Tahun ajaran tidak ditemukan")
    return year


def _default_paper(db: Session) -> ReportPaper:
    return paper_for_profile(get_school_profile(db))


def _default_grading_mode(db: Session, academic_year_id: UUID) -> GradingMode:
    stored = (
        db.query(ReportCard.grading_mode)
        .filter(ReportCard.academic_year_id == academic_year_id)
        .order_by(ReportCard.created_at)
        .limit(1)
        .scalar()
    )
    return stored or settings_grading_mode()


def resolve_settings(
    db: Session, academic_year_id: UUID | None = None
) -> ResolvedERaporSettings:
    year = (
        get_academic_year(db, academic_year_id)
        if academic_year_id is not None
        else active_academic_year(db)
    )
    row = (
        db.query(ERaporSettings)
        .filter(ERaporSettings.academic_year_id == year.id)
        .one_or_none()
    )
    if row is None:
        return ResolvedERaporSettings(
            row=None,
            academic_year=year,
            paper=_default_paper(db),
            grading_mode=_default_grading_mode(db, year.id),
        )
    try:
        paper = build_report_paper(
            row.report_paper_size,
            row.report_paper_width_mm,
            row.report_paper_height_mm,
            row.report_margin,
        )
    except (TypeError, ValueError):
        paper = _default_paper(db)
    return ResolvedERaporSettings(
        row=row,
        academic_year=year,
        paper=paper,
        grading_mode=row.grading_mode,
    )


def ensure_settings(db: Session, year: AcademicYear, actor: User | None = None) -> ERaporSettings:
    row = (
        db.query(ERaporSettings)
        .filter(ERaporSettings.academic_year_id == year.id)
        .one_or_none()
    )
    if row is not None:
        return row
    paper = _default_paper(db)
    now = datetime.now(timezone.utc)
    row = ERaporSettings(
        academic_year_id=year.id,
        report_paper_size=paper.size.value,
        report_paper_width_mm=paper.custom_width_mm,
        report_paper_height_mm=paper.custom_height_mm,
        report_margin=paper.margin.value,
        grading_mode=_default_grading_mode(db, year.id),
        updated_by=actor.id if actor else None,
        created_at=now,
        updated_at=now,
    )
    db.add(row)
    db.flush()
    return row


def paper_for_year(db: Session, academic_year_id: UUID) -> ReportPaper:
    return resolve_settings(db, academic_year_id).paper


def grading_mode_for_year(db: Session, academic_year_id: UUID) -> GradingMode:
    return resolve_settings(db, academic_year_id).grading_mode


def count_draft_cards(db: Session, academic_year_id: UUID) -> int:
    return (
        db.query(ReportCard)
        .filter(
            ReportCard.academic_year_id == academic_year_id,
            ReportCard.status == ReportStatus.DRAFT,
        )
        .count()
    )


def apply_settings(
    db: Session,
    year: AcademicYear,
    actor: User,
    *,
    grading_mode: GradingMode,
    paper_size: str,
    paper_width_mm: float,
    paper_height_mm: float,
    paper_margin: str,
) -> tuple[ERaporSettings, int]:
    """Persist settings and move every DRAFT card in the year to the mode.

    FINAL cards are deliberately excluded: they are historical snapshots.
    Paper/margin are read at PDF generation time, so they do not need to be
    copied to cards. Returns the settings row and the number of DRAFT cards in
    the year (the number the UI warns about).
    """

    try:
        build_report_paper(
            paper_size, paper_width_mm, paper_height_mm, paper_margin
        )
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    row = ensure_settings(db, year, actor)
    row.report_paper_size = paper_size
    row.report_paper_width_mm = paper_width_mm
    row.report_paper_height_mm = paper_height_mm
    row.report_margin = paper_margin
    row.grading_mode = grading_mode
    row.updated_by = actor.id
    row.updated_at = datetime.now(timezone.utc)

    cards = (
        db.query(ReportCard)
        .options(selectinload(ReportCard.subjects))
        .filter(
            ReportCard.academic_year_id == year.id,
            ReportCard.status == ReportStatus.DRAFT,
        )
        .all()
    )
    now = datetime.now(timezone.utc)
    for card in cards:
        if card.grading_mode == grading_mode:
            continue
        card.grading_mode = grading_mode
        card.updated_by = actor.id
        card.updated_at = now
        for subject in card.subjects:
            subject.final_score, subject.predicate = compute_final_score(
                grading_mode,
                subject.knowledge_score,
                subject.skills_score,
                subject.final_score,
                subject.kkm,
            )
    db.flush()
    return row, len(cards)


def apply_paper_settings(
    db: Session,
    year: AcademicYear,
    actor: User,
    *,
    paper_size: str,
    paper_width_mm: float,
    paper_height_mm: float,
    paper_margin: str,
) -> ReportPaper:
    """Backward-compatible paper-only update used by the legacy endpoint."""

    try:
        paper = build_report_paper(
            paper_size, paper_width_mm, paper_height_mm, paper_margin
        )
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    row = ensure_settings(db, year, actor)
    row.report_paper_size = paper_size
    row.report_paper_width_mm = paper_width_mm
    row.report_paper_height_mm = paper_height_mm
    row.report_margin = paper_margin
    row.updated_by = actor.id
    row.updated_at = datetime.now(timezone.utc)
    db.flush()
    return paper
