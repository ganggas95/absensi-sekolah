"""Per-academic-year E-Rapor settings, snapshots, audit, and DRAFT migration."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy.orm import Session, selectinload

from app.models import (
    AcademicYear,
    ERaporSettings,
    ERaporSettingsAudit,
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


def ensure_settings(
    db: Session, year: AcademicYear, actor: User | None = None
) -> ERaporSettings:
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


def clone_settings_for_year(
    db: Session,
    source_year: AcademicYear,
    target_year: AcademicYear,
    actor: User | None = None,
) -> ERaporSettings:
    """Copy the previous year's configuration, or create defaults."""

    source = (
        db.query(ERaporSettings)
        .filter(ERaporSettings.academic_year_id == source_year.id)
        .one_or_none()
    )
    if source is None:
        return ensure_settings(db, target_year, actor)
    row = (
        db.query(ERaporSettings)
        .filter(ERaporSettings.academic_year_id == target_year.id)
        .one_or_none()
    )
    if row is not None:
        return row
    now = datetime.now(timezone.utc)
    row = ERaporSettings(
        academic_year_id=target_year.id,
        report_paper_size=source.report_paper_size,
        report_paper_width_mm=source.report_paper_width_mm,
        report_paper_height_mm=source.report_paper_height_mm,
        report_margin=source.report_margin,
        grading_mode=source.grading_mode,
        updated_by=actor.id if actor else None,
        created_at=now,
        updated_at=now,
    )
    db.add(row)
    db.flush()
    return row


def paper_for_year(db: Session, academic_year_id: UUID) -> ReportPaper:
    return resolve_settings(db, academic_year_id).paper


def paper_for_card(db: Session, card: ReportCard) -> ReportPaper:
    """Use the FINAL snapshot when present; DRAFT uses the year settings."""

    if (
        card.status == ReportStatus.FINAL
        and card.paper_size is not None
        and card.paper_margin is not None
        and card.paper_width_mm is not None
        and card.paper_height_mm is not None
    ):
        try:
            return build_report_paper(
                card.paper_size,
                card.paper_width_mm,
                card.paper_height_mm,
                card.paper_margin,
            )
        except (TypeError, ValueError):
            pass
    return paper_for_year(db, card.academic_year_id)


def paper_signature(paper: ReportPaper) -> tuple:
    return (
        paper.size.value,
        round(paper.page_width_mm, 2),
        round(paper.page_height_mm, 2),
        paper.margin.value,
    )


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


def _settings_values(grading_mode: GradingMode, paper: ReportPaper) -> dict:
    return {
        "grading_mode": grading_mode.value,
        "paper": {
            "size": paper.size.value,
            "width_mm": float(paper.custom_width_mm),
            "height_mm": float(paper.custom_height_mm),
            "margin": paper.margin.value,
        },
    }


def record_audit(
    db: Session,
    year: AcademicYear,
    actor: User,
    *,
    action: str,
    old_values: dict | None,
    new_values: dict | None,
    affected_draft_cards: int,
) -> ERaporSettingsAudit:
    audit = ERaporSettingsAudit(
        academic_year_id=year.id,
        actor_id=actor.id,
        actor_name=actor.full_name,
        action=action,
        old_values=old_values,
        new_values=new_values,
        affected_draft_cards=affected_draft_cards,
        created_at=datetime.now(timezone.utc),
    )
    db.add(audit)
    db.flush()
    return audit


def preview_settings(
    db: Session, year: AcademicYear, grading_mode: GradingMode
) -> dict:
    cards = (
        db.query(ReportCard)
        .options(selectinload(ReportCard.subjects))
        .filter(
            ReportCard.academic_year_id == year.id,
            ReportCard.status == ReportStatus.DRAFT,
        )
        .all()
    )
    missing_kkm = [
        card
        for card in cards
        if not card.subjects or any(row.kkm is None for row in card.subjects)
    ]
    missing_final = [
        card
        for card in cards
        if not card.subjects
        or any(row.final_score is None for row in card.subjects)
    ]
    missing_components = [
        card
        for card in cards
        if not card.subjects
        or any(
            row.knowledge_score is None and row.skills_score is None
            for row in card.subjects
        )
    ]
    final_count = (
        db.query(ReportCard)
        .filter(
            ReportCard.academic_year_id == year.id,
            ReportCard.status == ReportStatus.FINAL,
        )
        .count()
    )
    warnings: list[str] = []
    if grading_mode == GradingMode.KKM and missing_kkm:
        warnings.append(
            f"{len(missing_kkm)} rapor DRAFT memiliki mapel tanpa KKM. "
            "Lengkapi KKM sebelum finalisasi."
        )
    if grading_mode == GradingMode.K13 and missing_components:
        warnings.append(
            f"{len(missing_components)} rapor DRAFT belum memiliki nilai "
            "Pengetahuan/Keterampilan."
        )
    if grading_mode in {GradingMode.KKM, GradingMode.MERDEKA} and missing_final:
        warnings.append(
            f"{len(missing_final)} rapor DRAFT belum memiliki nilai akhir."
        )
    return {
        "draft_card_count": len(cards),
        "final_card_count": final_count,
        "draft_cards_missing_kkm": len(missing_kkm),
        "draft_cards_missing_final": len(missing_final),
        "draft_cards_missing_components": len(missing_components),
        "warnings": warnings,
    }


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
) -> tuple[ERaporSettings, int, int]:
    """Persist settings and move every DRAFT card in the year to the mode.

    FINAL cards are deliberately excluded: they keep their own mode and paper
    snapshot. Returns (row, draft_count, changed_draft_count).
    """

    try:
        paper = build_report_paper(
            paper_size, paper_width_mm, paper_height_mm, paper_margin
        )
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    resolved_old = resolve_settings(db, year.id)
    old_values = _settings_values(resolved_old.grading_mode, resolved_old.paper)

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
    changed_cards = 0
    for card in cards:
        if card.grading_mode == grading_mode:
            continue
        changed_cards += 1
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
                subject.interval_length,
            )
    record_audit(
        db,
        year,
        actor,
        action="UPDATE",
        old_values=old_values,
        new_values=_settings_values(grading_mode, paper),
        affected_draft_cards=changed_cards,
    )
    db.flush()
    return row, len(cards), changed_cards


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
    resolved_old = resolve_settings(db, year.id)
    old_values = _settings_values(resolved_old.grading_mode, resolved_old.paper)
    row = ensure_settings(db, year, actor)
    row.report_paper_size = paper_size
    row.report_paper_width_mm = paper_width_mm
    row.report_paper_height_mm = paper_height_mm
    row.report_margin = paper_margin
    row.updated_by = actor.id
    row.updated_at = datetime.now(timezone.utc)
    record_audit(
        db,
        year,
        actor,
        action="PAPER_UPDATE",
        old_values=old_values,
        new_values=_settings_values(row.grading_mode, paper),
        affected_draft_cards=0,
    )
    db.flush()
    return paper
