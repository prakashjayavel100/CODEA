from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from typing import Optional, Tuple

from bson import ObjectId
from fastapi import HTTPException, UploadFile, status
from gridfs import GridFS
from PIL import Image, ImageOps, UnidentifiedImageError
from pymongo.database import Database as PymongoDatabase

from app.config import get_settings

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_MIME_TYPES = {"image/jpeg", "image/png", "image/webp"}
FORMAT_TO_EXT = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}
MAX_STORED_DIMENSION = 1600
GRIDFS_COLLECTION = "media_files"


def _put_in_db(
    db,
    *,
    data: bytes,
    filename: str,
    content_type: str,
    metadata: dict,
) -> str:
    if isinstance(db, PymongoDatabase):
        fs = GridFS(db, collection=GRIDFS_COLLECTION)
        return str(
            fs.put(
                data,
                filename=filename,
                content_type=content_type,
                metadata=metadata,
            )
        )

    # Fallback compatible with mongomock in automated tests
    file_oid = ObjectId()
    db[f"{GRIDFS_COLLECTION}.files"].insert_one(
        {
            "_id": file_oid,
            "filename": filename,
            "content_type": content_type,
            "length": len(data),
            "uploadDate": datetime.now(timezone.utc),
            "metadata": metadata,
            "data": data,
        }
    )
    return str(file_oid)


def load_media_file_from_db(db, file_id: str) -> Optional[Tuple[bytes, str]]:
    if not ObjectId.is_valid(file_id):
        return None
    oid = ObjectId(file_id)

    if isinstance(db, PymongoDatabase):
        fs = GridFS(db, collection=GRIDFS_COLLECTION)
        if not fs.exists(oid):
            return None
        grid_out = fs.get(oid)
        return grid_out.read(), (getattr(grid_out, "content_type", None) or "image/jpeg")

    doc = db[f"{GRIDFS_COLLECTION}.files"].find_one({"_id": oid})
    if not doc:
        return None
    return bytes(doc["data"]), doc.get("content_type", "image/jpeg")


def delete_media_file_from_db(db, file_id: str) -> None:
    if not file_id or not ObjectId.is_valid(file_id):
        return
    oid = ObjectId(file_id)
    if isinstance(db, PymongoDatabase):
        fs = GridFS(db, collection=GRIDFS_COLLECTION)
        try:
            fs.delete(oid)
        except Exception:
            pass
    else:
        db[f"{GRIDFS_COLLECTION}.files"].delete_one({"_id": oid})


def validate_and_store_image_in_db(
    db,
    file: UploadFile,
    *,
    student_id: str,
    slot: str,
) -> Tuple[str, str, str, bytes, str]:
    """Validate captured image, normalize EXIF orientation, store in MongoDB GridFS,
    and return (media_url, file_id_str, sha256_hex, processed_bytes, mime_type).
    """
    settings = get_settings()
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="An image file is required.",
        )

    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported image format. Please capture a JPG, PNG, or WEBP image.",
        )

    if file.content_type and file.content_type.lower() not in ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid image MIME type. Only JPEG, PNG, and WEBP images are allowed.",
        )

    raw_bytes = file.file.read(max_bytes + 1)
    if not raw_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Captured image file is empty.",
        )
    if len(raw_bytes) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"Image exceeds the maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB} MB.",
        )

    try:
        with Image.open(BytesIO(raw_bytes)) as img:
            img.verify()
        with Image.open(BytesIO(raw_bytes)) as img_check:
            img_format = (img_check.format or "").upper()
            if img_format not in FORMAT_TO_EXT:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Unsupported image encoding. Please use JPG, PNG, or WEBP.",
                )
            width, height = img_check.size
            if width < 50 or height < 50:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Image resolution is too small. Please capture a clear photograph.",
                )
    except HTTPException:
        raise
    except (UnidentifiedImageError, OSError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is not a valid image.",
        )

    # Store the exact original captured/uploaded photo bytes in MongoDB GridFS
    format_to_mime = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}
    mime_type = format_to_mime[img_format]
    safe_ext = FORMAT_TO_EXT[img_format]
    sha256_hex = hashlib.sha256(raw_bytes).hexdigest()

    file_id_str = _put_in_db(
        db,
        data=raw_bytes,
        filename=f"{slot}_{sha256_hex[:12]}{safe_ext}",
        content_type=mime_type,
        metadata={
            "student_id": student_id,
            "slot": slot,
            "sha256": sha256_hex,
            "width": width,
            "height": height,
            "original": True,
        },
    )
    media_url = f"/api/media/{file_id_str}"
    return media_url, file_id_str, sha256_hex, raw_bytes, mime_type


def store_generated_image_in_db(
    db,
    *,
    image_bytes: bytes,
    student_id: str,
    slot: str,
    mime_type: str = "image/jpeg",
) -> Tuple[str, str]:
    """Store a generated/annotated image (e.g., YOLO bounding-box output) in MongoDB GridFS."""
    sha256_hex = hashlib.sha256(image_bytes).hexdigest()
    ext = ".png" if mime_type == "image/png" else ".jpg"
    file_id_str = _put_in_db(
        db,
        data=image_bytes,
        filename=f"{slot}_{sha256_hex[:12]}{ext}",
        content_type=mime_type,
        metadata={
            "student_id": student_id,
            "slot": slot,
            "sha256": sha256_hex,
            "annotated": True,
        },
    )
    return f"/api/media/{file_id_str}", file_id_str


def read_image_bytes_from_db_or_disk(db, *, file_id: str | None, image_url: str) -> Tuple[bytes, str]:
    """Retrieve image bytes either from MongoDB GridFS or legacy local disk."""
    if file_id:
        loaded = load_media_file_from_db(db, file_id)
        if loaded is not None:
            return loaded

    if image_url.startswith("/api/media/"):
        extracted_id = image_url.rsplit("/", 1)[-1]
        loaded = load_media_file_from_db(db, extracted_id)
        if loaded is not None:
            return loaded

    if image_url.startswith("/uploads/"):
        disk_path = get_settings().UPLOAD_DIR / Path(image_url).name
        if disk_path.exists():
            ext = disk_path.suffix.lower()
            mime = "image/png" if ext == ".png" else "image/webp" if ext == ".webp" else "image/jpeg"
            return disk_path.read_bytes(), mime

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Image file not found in database.",
    )
