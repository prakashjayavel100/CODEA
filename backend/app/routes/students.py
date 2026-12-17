from __future__ import annotations

from typing import Any
from fastapi import APIRouter, Depends
from pymongo.database import Database

from app.database.mongodb import get_db
from app.schemas.student import StudentProfileUpdate, StudentPublicResponse
from app.services.auth_service import serialize_student, update_student_profile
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
