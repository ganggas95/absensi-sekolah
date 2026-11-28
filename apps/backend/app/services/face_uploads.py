"""Upload validation shared by face enrollment and face verification."""

from fastapi import HTTPException, UploadFile

ALLOWED_IMAGE_CONTENT_TYPES = {"image/jpeg", "image/png", "image/webp"}


def read_face_upload(upload: UploadFile, max_bytes: int) -> bytes:
    """Read an uploaded face photo with a hard size limit (never trust the client)."""

    content_type = (upload.content_type or "").split(";")[0].strip().lower()
    try:
        if content_type and content_type not in ALLOWED_IMAGE_CONTENT_TYPES:
            raise HTTPException(
                status_code=415,
                detail="Format foto wajah harus JPEG, PNG, atau WebP",
            )
        content = upload.file.read(max_bytes + 1)
    finally:
        upload.file.close()
    if len(content) > max_bytes:
        limit_mb = max(1, max_bytes // (1024 * 1024))
        raise HTTPException(
            status_code=413, detail=f"Ukuran foto wajah maksimal {limit_mb} MB"
        )
    if not content:
        raise HTTPException(
            status_code=422, detail="File foto wajah kosong atau tidak valid"
        )
    return content
