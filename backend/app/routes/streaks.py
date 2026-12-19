from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Depends, Query
from pymongo.database import Database

from app.database.mongodb import get_db
from app.services.badge_service import get_student_badges_overview
from app.services.streak_service import get_student_streak_calendar, get_student_streak_summary
from app.utils.security import get_current_student

router = APIRouter(prefix="/api/streaks", tags=["Daily Streaks & Achievements"])


@router.get("/me")
def get_my_streak_summary(
    student: dict[str, Any] = Depends(get_current_student),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return get_student_streak_summary(db, student)


@router.get("/calendar")
def get_my_streak_calendar(
    month: Optional[str] = Query(default=None, pattern=r"^\d{4}-\d{2}$"),
    student: dict[str, Any] = Depends(get_current_student),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return get_student_streak_calendar(db, student, month_str=month)


@router.get("/next-badge")
def get_my_next_badge(
    student: dict[str, Any] = Depends(get_current_student),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    summary = get_student_streak_summary(db, student)
    badges = get_student_badges_overview(db, student)
    return {
        "next_streak_milestone": summary.get("next_milestone"),
        "next_overall_badge": badges.next_badge.model_dump() if badges.next_badge else None,
        "current_streak": summary["current_streak"],
        "longest_streak": summary["longest_streak"],
        "total_qualifying_days": summary["total_qualifying_days"],
    }
