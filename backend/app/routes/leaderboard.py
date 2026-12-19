from __future__ import annotations

from typing import Any
from fastapi import APIRouter, Depends, Query
from pymongo.database import Database

from app.database.mongodb import get_db
from app.schemas.activity import LeaderboardResponse
from app.services.leaderboard_service import get_leaderboard
from app.utils.security import get_current_college_admin, get_current_student

router = APIRouter(tags=["Leaderboard"])


@router.get("/api/leaderboard", response_model=LeaderboardResponse)
def read_student_leaderboard(
    scope: str = Query(default="college", pattern="^(college|global)$"),
    limit: int = Query(default=50, ge=1, le=100),
    include_demo: bool = Query(default=False),
    current_student: dict[str, Any] = Depends(get_current_student),
    db: Database = Depends(get_db),
) -> LeaderboardResponse:
    college_id = current_student.get("college_id") if scope == "college" else None
    return get_leaderboard(
        db=db,
        college_id=college_id,
        current_student=current_student,
        limit=limit,
        include_demo=include_demo,
    )


@router.get("/api/college/leaderboard", response_model=LeaderboardResponse)
def read_college_leaderboard(
    limit: int = Query(default=50, ge=1, le=100),
    include_demo: bool = Query(default=False),
    college: dict[str, Any] = Depends(get_current_college_admin),
    db: Database = Depends(get_db),
) -> LeaderboardResponse:
    return get_leaderboard(
        db=db,
        college_id=college["_id"],
        current_student=None,
        limit=limit,
        include_demo=include_demo,
    )
