from __future__ import annotations

from typing import List
from fastapi import APIRouter, Depends
from pymongo.database import Database

from app.database.mongodb import get_db
from app.schemas.activity import ActivityResponse
from app.services.activity_service import get_activity, list_activities

router = APIRouter(prefix="/api/activities", tags=["Eco Activities"])


@router.get("", response_model=List[ActivityResponse])
def get_activities(db: Database = Depends(get_db)) -> List[ActivityResponse]:
    return list_activities(db)


@router.get("/{activity_id}", response_model=ActivityResponse)
def get_activity_details(activity_id: str, db: Database = Depends(get_db)) -> ActivityResponse:
    return get_activity(db, activity_id)
