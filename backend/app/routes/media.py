from __future__ import annotations

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Response, status
from pymongo.database import Database

from app.database.mongodb import get_db
from app.utils.image_storage import load_media_file_from_db

router = APIRouter(prefix="/api/media", tags=["Media Storage"])


@router.get("/{file_id}")
def get_stored_image(file_id: str, db: Database = Depends(get_db)) -> Response:
    """Serve stored activity photographs directly from MongoDB GridFS."""
    if not ObjectId.is_valid(file_id):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid media ID.")

    loaded = load_media_file_from_db(db, file_id)
    if loaded is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Image not found.")

    data, content_type = loaded
    return Response(
        content=data,
        media_type=content_type,
        headers={
            "Cache-Control": "public, max-age=31536000, immutable",
            "Cross-Origin-Resource-Policy": "cross-origin",
            "Access-Control-Allow-Origin": "*",
        },
    )
