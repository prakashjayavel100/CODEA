from __future__ import annotations

from typing import Any
from fastapi import APIRouter, Depends
from pymongo.database import Database

from app.database.mongodb import get_db
from app.schemas.college import CollegeAuthResponse, CollegeLoginRequest
from app.schemas.student import LoginRequest, StudentAuthResponse
from app.services.auth_service import (
    authenticate_college_admin,
    authenticate_student,
    serialize_college,
    serialize_student,
)
from app.utils.security import ROLE_COLLEGE_ADMIN, get_current_actor

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/college/login", response_model=CollegeAuthResponse)
def college_login(payload: CollegeLoginRequest, db: Database = Depends(get_db)) -> CollegeAuthResponse:
    return authenticate_college_admin(db, payload)


@router.post("/student/login", response_model=StudentAuthResponse)
def student_login(payload: LoginRequest, db: Database = Depends(get_db)) -> StudentAuthResponse:
    return authenticate_student(db, payload)


@router.get("/me")
def me(
    actor: dict[str, Any] = Depends(get_current_actor),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    if actor["role"] == ROLE_COLLEGE_ADMIN:
        return {
            "role": ROLE_COLLEGE_ADMIN,
            "college": serialize_college(actor["doc"]).model_dump(),
        }
    return {
        "role": "student",
        "student": serialize_student(db, actor["doc"]).model_dump(),
    }
