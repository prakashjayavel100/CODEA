from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from pymongo.database import Database

from app.database.mongodb import get_db
from app.services.location_lock_service import (
    acquire_before_location_lock,
    get_active_locks_for_student,
    release_student_lock,
)
from app.utils.security import get_current_student

router = APIRouter(prefix="/api/location-locks", tags=["Location Reservations"])


class BeforeLockRequest(BaseModel):
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    activity_id: Optional[str] = None


@router.post("/before", status_code=status.HTTP_201_CREATED)
def create_before_location_lock(
    payload: BeforeLockRequest,
    current_student: dict[str, Any] = Depends(get_current_student),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return acquire_before_location_lock(
        db,
        student=current_student,
        latitude=payload.latitude,
        longitude=payload.longitude,
        activity_id=payload.activity_id,
    )


@router.get("/active")
def get_active_location_locks(
    current_student: dict[str, Any] = Depends(get_current_student),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return get_active_locks_for_student(db, student=current_student)


@router.delete("/me")
def release_my_location_lock(
    current_student: dict[str, Any] = Depends(get_current_student),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    released = release_student_lock(db, student_oid=current_student["_id"], target_status="released")
    return {"released": released}
