from __future__ import annotations

from typing import Any, List
from fastapi import HTTPException, status
from pymongo import ASCENDING
from pymongo.database import Database

from app.schemas.activity import ActivityResponse
from app.utils.security import parse_object_id


def serialize_activity(doc: dict[str, Any]) -> ActivityResponse:
    return ActivityResponse(
        id=str(doc["_id"]),
        slug=doc["slug"],
        activity_name=doc["activity_name"],
        activity_type=doc.get("activity_type", "cleaning"),
        category=doc.get("category", "general"),
        description=doc["description"],
        instructions=doc.get("instructions", []),
        required_proof=doc.get("required_proof", ""),
        points=int(doc["points"]),
        difficulty=doc["difficulty"],
        image_url=doc["image_url"],
        requires_before_after=bool(doc.get("requires_before_after", True)),
        minimum_ai_score=int(doc.get("minimum_ai_score", 60)),
        is_primary=bool(doc.get("is_primary", False)),
        is_active=bool(doc.get("is_active", True)),
    )


def list_activities(db: Database) -> List[ActivityResponse]:
    docs = list(
        db.activities.find({"is_active": True}).sort(
            [("is_primary", -1), ("display_order", ASCENDING)]
        )
    )
    return [serialize_activity(doc) for doc in docs]


def get_activity_doc(db: Database, activity_id: str) -> dict[str, Any]:
    oid = parse_object_id(activity_id, "activity ID")
    doc = db.activities.find_one({"_id": oid, "is_active": True})
    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Eco activity not found.",
        )
    return doc


def get_activity(db: Database, activity_id: str) -> ActivityResponse:
    return serialize_activity(get_activity_doc(db, activity_id))
