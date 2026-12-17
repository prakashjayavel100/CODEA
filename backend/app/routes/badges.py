from __future__ import annotations

from typing import Any, List
from fastapi import APIRouter, Depends
from pymongo import ASCENDING
from pymongo.database import Database

from app.database.mongodb import get_db
from app.schemas.activity import BadgeResponse, BadgesOverviewResponse
from app.services.badge_service import get_student_badges_overview
from app.utils.security import get_current_student

router = APIRouter(prefix="/api/badges", tags=["Badges"])


@router.get("", response_model=List[BadgeResponse])
def list_all_badges(db: Database = Depends(get_db)) -> List[BadgeResponse]:
    docs = list(
        db.badges.find().sort([("points_requirement", ASCENDING), ("activity_requirement", ASCENDING)])
    )
    return [
        BadgeResponse(
            id=str(doc["_id"]),
            slug=doc["slug"],
            badge_name=doc["badge_name"],
            description=doc["description"],
            points_requirement=doc.get("points_requirement"),
            activity_requirement=doc.get("activity_requirement"),
            category_requirement=doc.get("category_requirement"),
            image_url=doc["image_url"],
            earned=False,
        )
        for doc in docs
    ]


@router.get("/me", response_model=BadgesOverviewResponse)
def get_my_badges(
    current_student: dict[str, Any] = Depends(get_current_student),
    db: Database = Depends(get_db),
) -> BadgesOverviewResponse:
    return get_student_badges_overview(db=db, student=current_student)
