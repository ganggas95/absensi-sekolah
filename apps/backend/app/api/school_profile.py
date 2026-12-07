from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import require_admin
from app.models import SchoolHeadmaster, SchoolProfile, User
from app.schemas import (
    SchoolCurrentHeadmasterOut,
    SchoolHeadmasterCreate,
    SchoolHeadmasterOut,
    SchoolHeadmasterUpdate,
    SchoolLogoOut,
    SchoolProfileOut,
    SchoolProfileUpdate,
    SchoolProfileWithHistory,
    SchoolPublicProfile,
)
from app.services.attendance_records import local_today
from app.services import logo_storage
from app.services.school_profile import (
    DEFAULT_SCHOOL_NAME,
    DEFAULT_SHORT_NAME,
    create_headmaster,
    current_headmaster,
    ensure_school_profile,
    get_school_profile,
    headmaster_for_date,
    update_headmaster,
)

router = APIRouter(prefix="/api/v1/school-profile")


def _history(db: Session) -> list[SchoolHeadmaster]:
    return (
        db.query(SchoolHeadmaster)
        .order_by(SchoolHeadmaster.start_date.desc(), SchoolHeadmaster.id)
        .all()
    )


def _profile_response(db: Session, profile: SchoolProfile) -> SchoolProfileWithHistory:
    headmasters = _history(db)
    current = current_headmaster(db)
    base = SchoolProfileOut.model_validate(profile).model_dump()
    return SchoolProfileWithHistory(
        **base,
        headmasters=[SchoolHeadmasterOut.model_validate(item) for item in headmasters],
        current_headmaster=(
            SchoolHeadmasterOut.model_validate(current) if current else None
        ),
    )


@router.get("", response_model=SchoolProfileWithHistory)
def get_profile(
    current: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    profile = ensure_school_profile(db, current)
    db.commit()
    db.refresh(profile)
    return _profile_response(db, profile)


@router.put("", response_model=SchoolProfileWithHistory)
def update_profile(
    payload: SchoolProfileUpdate,
    current: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    profile = ensure_school_profile(db, current)
    for key, value in payload.model_dump().items():
        setattr(profile, key, value)
    profile.updated_by = current.id
    db.commit()
    db.refresh(profile)
    return _profile_response(db, profile)


@router.post("/logo", response_model=SchoolLogoOut)
def upload_logo(
    logo: UploadFile = File(...),
    current: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    data = logo_storage.read_logo_upload(logo)
    profile = ensure_school_profile(db, current)
    old_logo_url = profile.logo_url
    path, logo_url = logo_storage.store_logo(data)
    profile.logo_url = logo_url
    profile.updated_by = current.id
    try:
        db.commit()
    except Exception:
        db.rollback()
        path.unlink(missing_ok=True)
        raise
    if old_logo_url and old_logo_url != logo_url:
        logo_storage.delete_logo_file(old_logo_url)
    return SchoolLogoOut(logo_url=logo_url)


@router.delete("/logo", status_code=204)
def remove_logo(
    current: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    profile = ensure_school_profile(db, current)
    old_logo_url = profile.logo_url
    profile.logo_url = None
    profile.updated_by = current.id
    db.commit()
    logo_storage.delete_logo_file(old_logo_url)


@router.get("/logo/{logo_id}")
def serve_logo(logo_id: UUID):
    path = logo_storage.LOGO_STORAGE_DIR / f"{logo_id}.png"
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Logo sekolah tidak ditemukan")
    return FileResponse(
        path,
        media_type="image/png",
        headers={"Cache-Control": "public, max-age=31536000, immutable"},
    )


@router.get("/public", response_model=SchoolPublicProfile)
def public_profile(db: Session = Depends(get_db)):
    profile = get_school_profile(db)
    headmaster = headmaster_for_date(db, local_today())
    return SchoolPublicProfile(
        name=profile.name if profile and profile.name else DEFAULT_SCHOOL_NAME,
        short_name=(
            profile.short_name if profile and profile.short_name else DEFAULT_SHORT_NAME
        ),
        address=profile.address if profile else None,
        city=profile.city if profile else None,
        npsn=profile.npsn if profile else None,
        logo_url=profile.logo_url if profile else None,
        vision=profile.vision if profile else None,
        mission=profile.mission if profile else None,
        current_headmaster=(
            SchoolCurrentHeadmasterOut(
                name=headmaster.name,
                nip=headmaster.nip,
                start_date=headmaster.start_date,
            )
            if headmaster
            else None
        ),
    )


@router.get("/headmasters", response_model=list[SchoolHeadmasterOut])
def list_headmasters(
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return _history(db)


@router.post("/headmasters", response_model=SchoolHeadmasterOut, status_code=201)
def add_headmaster(
    payload: SchoolHeadmasterCreate,
    current: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    headmaster = create_headmaster(
        db,
        name=payload.name,
        nip=payload.nip,
        start_date=payload.start_date,
        end_date=payload.end_date,
        close_current=payload.close_current,
        actor=current,
    )
    db.commit()
    db.refresh(headmaster)
    return headmaster


@router.put("/headmasters/{headmaster_id}", response_model=SchoolHeadmasterOut)
def edit_headmaster(
    headmaster_id: UUID,
    payload: SchoolHeadmasterUpdate,
    current: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    headmaster = db.get(SchoolHeadmaster, headmaster_id)
    if not headmaster:
        raise HTTPException(status_code=404, detail="Kepala sekolah tidak ditemukan")
    values = payload.model_dump(exclude_unset=True)
    if "name" in values and not values["name"]:
        raise HTTPException(status_code=422, detail="Nama kepala sekolah wajib diisi")
    if "start_date" in values and values["start_date"] is None:
        raise HTTPException(status_code=422, detail="Tanggal mulai wajib diisi")
    headmaster = update_headmaster(db, headmaster, values=values, actor=current)
    db.commit()
    db.refresh(headmaster)
    return headmaster


@router.delete("/headmasters/{headmaster_id}", status_code=204)
def delete_headmaster(
    headmaster_id: UUID,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    headmaster = db.get(SchoolHeadmaster, headmaster_id)
    if not headmaster:
        raise HTTPException(status_code=404, detail="Kepala sekolah tidak ditemukan")
    db.delete(headmaster)
    db.commit()
