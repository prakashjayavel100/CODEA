from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from pymongo.database import Database

from app.database.mongodb import get_db
from app.services.admin_monitoring_service import (
    get_full_student_monitoring_detail,
    get_student_activities_history,
    get_student_badges_monitoring_history,
    get_student_points_monitoring_history,
    get_student_quiz_monitoring_history,
    get_student_streaks_monitoring_history,
    list_monitored_students,
)
from app.services.college_service import get_student_for_college
from app.services.streak_service import get_college_streak_config, update_college_streak_config
from app.utils.security import get_current_college_admin

router = APIRouter(prefix="/api/admin/monitoring", tags=["Admin Student Monitoring"])


class StreakConfigUpdateRequest(BaseModel):
    required_eco_activities: int = Field(..., ge=0, le=10)
    required_quizzes: int = Field(..., ge=0, le=10)
    date_override: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")


@router.get("/streak-config")
def admin_get_streak_config(
    college: dict[str, Any] = Depends(get_current_college_admin),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return get_college_streak_config(db, college["_id"])


@router.put("/streak-config")
def admin_update_streak_config(
    payload: StreakConfigUpdateRequest,
    college: dict[str, Any] = Depends(get_current_college_admin),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return update_college_streak_config(
        db,
        college["_id"],
        required_eco_activities=payload.required_eco_activities,
        required_quizzes=payload.required_quizzes,
        date_override=payload.date_override,
    )


@router.get("/students")
def admin_list_monitored_students(
    search: Optional[str] = Query(default=None),
    department: Optional[str] = Query(default=None),
    activity_slug: Optional[str] = Query(default=None),
    submission_status: Optional[str] = Query(default=None),
    quiz_status: Optional[str] = Query(default=None),
    streak_filter: Optional[str] = Query(default=None),
    badge_slug: Optional[str] = Query(default=None),
    date_from: Optional[str] = Query(default=None),
    date_to: Optional[str] = Query(default=None),
    college: dict[str, Any] = Depends(get_current_college_admin),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return list_monitored_students(
        db,
        college,
        search=search,
        department=department,
        activity_slug=activity_slug,
        submission_status=submission_status,
        quiz_status=quiz_status,
        streak_filter=streak_filter,
        badge_slug=badge_slug,
        date_from=date_from,
        date_to=date_to,
    )


@router.get("/students/{student_id}")
def admin_get_student_monitoring_detail(
    student_id: str,
    date_from: Optional[str] = Query(default=None),
    date_to: Optional[str] = Query(default=None),
    month: Optional[str] = Query(default=None, pattern=r"^\d{4}-\d{2}$"),
    college: dict[str, Any] = Depends(get_current_college_admin),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return get_full_student_monitoring_detail(
        db,
        college,
        student_id,
        date_from=date_from,
        date_to=date_to,
        month=month,
    )


@router.get("/students/{student_id}/activities")
def admin_get_student_activities(
    student_id: str,
    date_from: Optional[str] = Query(default=None),
    date_to: Optional[str] = Query(default=None),
    college: dict[str, Any] = Depends(get_current_college_admin),
    db: Database = Depends(get_db),
) -> list[dict[str, Any]]:
    student = get_student_for_college(db, college, student_id)
    return get_student_activities_history(db, student, date_from=date_from, date_to=date_to)


@router.get("/students/{student_id}/quizzes")
def admin_get_student_quizzes(
    student_id: str,
    date_from: Optional[str] = Query(default=None),
    date_to: Optional[str] = Query(default=None),
    college: dict[str, Any] = Depends(get_current_college_admin),
    db: Database = Depends(get_db),
) -> list[dict[str, Any]]:
    student = get_student_for_college(db, college, student_id)
    return get_student_quiz_monitoring_history(db, student, date_from=date_from, date_to=date_to)


@router.get("/students/{student_id}/points")
def admin_get_student_points(
    student_id: str,
    date_from: Optional[str] = Query(default=None),
    date_to: Optional[str] = Query(default=None),
    college: dict[str, Any] = Depends(get_current_college_admin),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    student = get_student_for_college(db, college, student_id)
    return get_student_points_monitoring_history(db, student, date_from=date_from, date_to=date_to)


@router.get("/students/{student_id}/streaks")
def admin_get_student_streaks(
    student_id: str,
    month: Optional[str] = Query(default=None, pattern=r"^\d{4}-\d{2}$"),
    college: dict[str, Any] = Depends(get_current_college_admin),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    student = get_student_for_college(db, college, student_id)
    return get_student_streaks_monitoring_history(db, student, month=month)


@router.get("/students/{student_id}/badges")
def admin_get_student_badges(
    student_id: str,
    college: dict[str, Any] = Depends(get_current_college_admin),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    student = get_student_for_college(db, college, student_id)
    return get_student_badges_monitoring_history(db, student)
