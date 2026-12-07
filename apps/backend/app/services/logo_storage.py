import logging
import warnings
from io import BytesIO
from pathlib import Path
from urllib.parse import urlsplit
from uuid import UUID, uuid4

from fastapi import HTTPException, UploadFile
from PIL import Image, ImageOps

from app.core.config import get_settings

LOGO_URL_PREFIX = "/api/v1/school-profile/logo/"
LOGO_STORAGE_DIR = get_settings().media_dir.resolve() / "school"
MAX_LOGO_UPLOAD_BYTES = 2 * 1024 * 1024
MAX_LOGO_PIXELS = 16_000_000
MAX_LOGO_DIMENSION = 4000
MIN_LOGO_DIMENSION = 64
logger = logging.getLogger(__name__)


def read_logo_upload(upload: UploadFile) -> bytes:
    """Validate an uploaded logo and return a normalized PNG image."""

    content = upload.file.read(MAX_LOGO_UPLOAD_BYTES + 1)
    try:
        if len(content) > MAX_LOGO_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="Ukuran logo maksimal 2 MB")
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                image = Image.open(BytesIO(content))
                if image.format not in {"JPEG", "PNG", "WEBP"}:
                    raise HTTPException(
                        status_code=415,
                        detail="Format logo harus JPEG, PNG, atau WebP",
                    )
                if image.width * image.height > MAX_LOGO_PIXELS:
                    raise HTTPException(
                        status_code=413, detail="Resolusi logo terlalu besar"
                    )
                if (
                    image.width > MAX_LOGO_DIMENSION
                    or image.height > MAX_LOGO_DIMENSION
                ):
                    raise HTTPException(
                        status_code=413,
                        detail=f"Dimensi logo maksimal {MAX_LOGO_DIMENSION}x{MAX_LOGO_DIMENSION} piksel",
                    )
                if (
                    image.width < MIN_LOGO_DIMENSION
                    or image.height < MIN_LOGO_DIMENSION
                ):
                    raise HTTPException(
                        status_code=422,
                        detail=f"Dimensi logo minimal {MIN_LOGO_DIMENSION}x{MIN_LOGO_DIMENSION} piksel",
                    )
                image.verify()
                image = ImageOps.exif_transpose(Image.open(BytesIO(content)))
                image.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
                if "A" in image.getbands():
                    image = image.convert("RGBA")
                else:
                    image = image.convert("RGB")
                output = BytesIO()
                image.save(output, format="PNG", optimize=True)
        except HTTPException:
            raise
        except (
            Image.DecompressionBombError,
            Image.DecompressionBombWarning,
            OSError,
            SyntaxError,
            ValueError,
        ):
            raise HTTPException(
                status_code=415,
                detail="File bukan gambar logo yang valid atau tidak dapat diproses",
            )
        return output.getvalue()
    finally:
        upload.file.close()


def store_logo(data: bytes) -> tuple[Path, str]:
    logo_id = uuid4()
    LOGO_STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    path = LOGO_STORAGE_DIR / f"{logo_id}.png"
    temporary_path = LOGO_STORAGE_DIR / f".{logo_id}.tmp"
    temporary_path.write_bytes(data)
    temporary_path.replace(path)
    return path, f"{LOGO_URL_PREFIX}{logo_id}"


def logo_path_from_url(logo_url: str | None) -> Path | None:
    if not logo_url:
        return None
    path = urlsplit(logo_url).path
    if not path.startswith(LOGO_URL_PREFIX):
        return None
    try:
        logo_id = UUID(path.removeprefix(LOGO_URL_PREFIX))
    except ValueError:
        return None
    return LOGO_STORAGE_DIR / f"{logo_id}.png"


def delete_logo_file(logo_url: str | None) -> None:
    path = logo_path_from_url(logo_url)
    if not path:
        return
    try:
        path.unlink(missing_ok=True)
    except OSError:
        logger.warning("Could not remove school logo %s", path)


def default_logo_path() -> Path:
    from app.services.student_cards import LOGO_PATH

    return LOGO_PATH
