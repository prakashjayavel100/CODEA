from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from fastapi import APIRouter, Depends, File, UploadFile
from pymongo.database import Database

from app.database.mongodb import get_db
from app.schemas.student import StudentProfileUpdate, StudentPublicResponse
from app.services.auth_service import serialize_student, update_student_profile
from app.utils.image_storage import delete_media_file_from_db, validate_and_store_image_in_db
from app.utils.security import get_current_student

router = APIRouter(prefix="/api/students", tags=["Students"])


@router.get("/me", response_model=StudentPublicResponse)
def get_my_profile(
    current_student: dict[str, Any] = Depends(get_current_student),
    db: Database = Depends(get_db),
) -> StudentPublicResponse:
    return serialize_student(db, current_student)


@router.put("/me", response_model=StudentPublicResponse)
def update_my_profile(
    payload: StudentProfileUpdate,
    current_student: dict[str, Any] = Depends(get_current_student),
    db: Database = Depends(get_db),
) -> StudentPublicResponse:
    return update_student_profile(db, current_student, payload)


@router.post("/me/avatar", response_model=StudentPublicResponse)
def upload_my_avatar(
    avatar: UploadFile = File(...),
    current_student: dict[str, Any] = Depends(get_current_student),
    db: Database = Depends(get_db),
) -> StudentPublicResponse:
    media_url, file_id, _, _, _ = validate_and_store_image_in_db(
        db,
        avatar,
        student_id=str(current_student["_id"]),
        slot="student_avatar",
    )
    old_file_id = current_student.get("avatar_file_id")
    db.students.update_one(
        {"_id": current_student["_id"]},
        {
            "$set": {
                "avatar_url": media_url,
                "avatar_file_id": file_id,
                "updated_at": datetime.now(timezone.utc),
            }
        },
    )
    if old_file_id and old_file_id != file_id:
        delete_media_file_from_db(db, old_file_id)
    refreshed = db.students.find_one({"_id": current_student["_id"]})
    return serialize_student(db, refreshed)
