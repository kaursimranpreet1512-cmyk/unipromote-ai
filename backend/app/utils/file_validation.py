from pathlib import Path

from fastapi import HTTPException, UploadFile
from PIL import Image, UnidentifiedImageError

from app.config import settings
from app.models import AssetType

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png"}
VIDEO_EXTENSIONS = {".mp4"}

CHUNK_SIZE = 1024 * 1024  # 1 MB


def detect_asset_type(filename: str) -> AssetType:
    ext = Path(filename).suffix.lower()
    if ext in IMAGE_EXTENSIONS:
        return AssetType.IMAGE
    if ext in VIDEO_EXTENSIONS:
        return AssetType.VIDEO
    raise HTTPException(
        status_code=400,
        detail=f"Unsupported file type '{ext}'. Allowed: JPG, PNG, MP4.",
    )


async def save_upload(file: UploadFile, dest: Path) -> int:
    """File ko chunks mein save karta hai, size limit check karta hai. Size (bytes) return karta hai."""
    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    size = 0
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        with open(dest, "wb") as out:
            while chunk := await file.read(CHUNK_SIZE):
                size += len(chunk)
                if size > max_bytes:
                    raise HTTPException(
                        status_code=413,
                        detail=f"File too large. Max allowed is {settings.MAX_UPLOAD_MB} MB.",
                    )
                out.write(chunk)
    except HTTPException:
        dest.unlink(missing_ok=True)
        raise
    if size == 0:
        dest.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    return size


def verify_image(path: Path) -> None:
    """Check karta hai ki file sach mein valid image hai (sirf extension nahi)."""
    try:
        with Image.open(path) as img:
            img.verify()
    except (UnidentifiedImageError, OSError, SyntaxError):
        path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail="Corrupted or invalid image file.")


def verify_video_header(path: Path) -> None:
    """MP4 file ke shuru mein 'ftyp' signature hota hai. Basic validity check."""
    with open(path, "rb") as f:
        header = f.read(12)
    if len(header) < 12 or header[4:8] != b"ftyp":
        path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail="Corrupted or invalid MP4 file.")