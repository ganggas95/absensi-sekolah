from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models import SchoolHeadmaster, SchoolProfile, User
from app.services.logo_storage import default_logo_path, logo_path_from_url

DEFAULT_SCHOOL_NAME = "SMPI Bina Cendekia Aqwam"
DEFAULT_SHORT_NAME = "SMPI"


@dataclass(frozen=True)
class SchoolBranding:
    name: str
    short_name: str | None
    foundation_name: str | None
    accreditation_status: str | None
    accreditation_number: str | None
    website: str | None
    email: str | None
    phone: str | None
    report_place: str | None
    address: str | None
    city: str | None
    npsn: str | None
    logo_url: str | None
    logo_path: Path


def get_school_profile(db: Session) -> SchoolProfile | None:
    return db.query(SchoolProfile).order_by(SchoolProfile.id).first()


def ensure_school_profile(db: Session, actor: User | None = None) -> SchoolProfile:
    profile = get_school_profile(db)
    if profile:
        return profile
    now = datetime.now(timezone.utc)
    profile = SchoolProfile(
        id=1,
        name=DEFAULT_SCHOOL_NAME,
        short_name=DEFAULT_SHORT_NAME,
        created_by=actor.id if actor else None,
        updated_by=actor.id if actor else None,
        created_at=now,
        updated_at=now,
    )
    db.add(profile)
    db.flush()
    return profile


def get_school_branding(db: Session) -> SchoolBranding:
    profile = get_school_profile(db)
    name = profile.name if profile and profile.name else DEFAULT_SCHOOL_NAME
    logo_url = profile.logo_url if profile else None
    logo_path = logo_path_from_url(logo_url)
    if not logo_path or not logo_path.is_file():
        logo_path = default_logo_path()
    return SchoolBranding(
        name=name,
        short_name=profile.short_name if profile else DEFAULT_SHORT_NAME,
        foundation_name=profile.foundation_name if profile else None,
        accreditation_status=profile.accreditation_status if profile else None,
        accreditation_number=profile.accreditation_number if profile else None,
        website=profile.website if profile else None,
        email=profile.email if profile else None,
        phone=profile.phone if profile else None,
        report_place=profile.report_place if profile else None,
        address=profile.address if profile else None,
        city=profile.city if profile else None,
        npsn=profile.npsn if profile else None,
        logo_url=logo_url,
        logo_path=logo_path,
    )


def headmaster_for_date(db: Session, value: date) -> SchoolHeadmaster | None:
    return (
        db.query(SchoolHeadmaster)
        .filter(
            SchoolHeadmaster.start_date <= value,
            or_(
                SchoolHeadmaster.end_date.is_(None),
                SchoolHeadmaster.end_date >= value,
            ),
        )
        .order_by(SchoolHeadmaster.start_date.desc())
        .first()
    )


def current_headmaster(db: Session) -> SchoolHeadmaster | None:
    return (
        db.query(SchoolHeadmaster)
        .filter(SchoolHeadmaster.end_date.is_(None))
        .order_by(SchoolHeadmaster.start_date.desc())
        .first()
    )


def _validate_period(
    db: Session,
    start_date: date,
    end_date: date | None,
    exclude_id: UUID | None = None,
) -> None:
    if end_date and end_date < start_date:
        raise HTTPException(
            status_code=422,
            detail="Tanggal selesai tidak boleh sebelum tanggal mulai",
        )
    query = db.query(SchoolHeadmaster).filter(
        SchoolHeadmaster.start_date <= (end_date or date.max),
        or_(
            SchoolHeadmaster.end_date.is_(None),
            SchoolHeadmaster.end_date >= start_date,
        ),
    )
    if exclude_id:
        query = query.filter(SchoolHeadmaster.id != exclude_id)
    if query.first():
        raise HTTPException(
            status_code=409,
            detail="Periode kepala sekolah bertabrakan dengan riwayat yang ada",
        )
    if end_date is None:
        open_query = db.query(SchoolHeadmaster).filter(
            SchoolHeadmaster.end_date.is_(None)
        )
        if exclude_id:
            open_query = open_query.filter(SchoolHeadmaster.id != exclude_id)
        if open_query.first():
            raise HTTPException(
                status_code=409,
                detail="Sudah ada kepala sekolah aktif; tutup periodenya terlebih dahulu",
            )


def create_headmaster(
    db: Session,
    *,
    name: str,
    nip: str | None,
    start_date: date,
    end_date: date | None,
    close_current: bool,
    actor: User,
) -> SchoolHeadmaster:
    now = datetime.now(timezone.utc)
    if end_date is None and close_current:
        active = current_headmaster(db)
        if active:
            if active.start_date >= start_date:
                raise HTTPException(
                    status_code=422,
                    detail="Tanggal mulai kepala sekolah baru harus setelah kepala sekolah aktif",
                )
            active.end_date = start_date - timedelta(days=1)
            active.updated_by = actor.id
            active.updated_at = now
            db.flush()
    _validate_period(db, start_date, end_date)
    headmaster = SchoolHeadmaster(
        name=name,
        nip=nip,
        start_date=start_date,
        end_date=end_date,
        created_by=actor.id,
        updated_by=actor.id,
        created_at=now,
        updated_at=now,
    )
    db.add(headmaster)
    db.flush()
    return headmaster


def update_headmaster(
    db: Session,
    headmaster: SchoolHeadmaster,
    *,
    values: dict,
    actor: User,
) -> SchoolHeadmaster:
    next_start = values.get("start_date", headmaster.start_date)
    next_end = values.get("end_date", headmaster.end_date)
    _validate_period(db, next_start, next_end, exclude_id=headmaster.id)
    for key, value in values.items():
        setattr(headmaster, key, value)
    headmaster.updated_by = actor.id
    headmaster.updated_at = datetime.now(timezone.utc)
    db.flush()
    return headmaster
