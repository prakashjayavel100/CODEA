from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, List, Optional
from fastapi import APIRouter, Depends, File, Header, HTTPException, Query, UploadFile, status
from pymongo.database import Database

from app.config import get_settings
from app.database.mongodb import get_db
from app.schemas.college import (
    CollegeCreateRequest,
    CollegeLocationResponse,
    CollegeLocationUpdate,
    CollegeProfileUpdate,
    CollegePublicResponse,
    CollegeSummaryItem,
)
from app.schemas.student import (
    CollegeStudentCreateRequest,
    CollegeStudentUpdateRequest,
    StudentPublicResponse,
)
from app.services.auth_service import serialize_college, serialize_student
from app.services.college_service import (
    create_college,
    create_student_for_college,
    delete_or_deactivate_student_for_college,
    get_college_location,
    get_student_for_college,
    list_colleges_summary,
    list_students_for_college,
    update_college_location,
    update_college_profile,
    update_student_for_college,
)
from app.services.history_service import list_student_submissions
from app.utils.image_storage import delete_media_file_from_db, validate_and_store_image_in_db
from app.utils.security import get_current_college_admin

router = APIRouter(tags=["Colleges & Student Management"])


def _verify_controlled_college_setup(
    db: Database,
    x_setup_key: Optional[str],
) -> None:
    """Allow initial college creation or controlled setup using configured setup key."""
    existing_count = db.colleges.count_documents({}, limit=1)
    if existing_count == 0:
        return

    configured_key = (get_settings().ADMIN_SETUP_KEY or "").strip()
    if configured_key and x_setup_key == configured_key:
        return

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Public college self-registration is restricted. Provide a valid X-Setup-Key header.",
    )


@router.post("/api/colleges", response_model=CollegePublicResponse, status_code=status.HTTP_201_CREATED)
def register_college(
    payload: CollegeCreateRequest,
    x_setup_key: Optional[str] = Header(default=None, alias="X-Setup-Key"),
    db: Database = Depends(get_db),
) -> CollegePublicResponse:
    _verify_controlled_college_setup(db, x_setup_key)
    return create_college(db, payload)


@router.get("/api/colleges", response_model=List[CollegeSummaryItem])
def get_colleges(db: Database = Depends(get_db)) -> List[CollegeSummaryItem]:
    return list_colleges_summary(db)


@router.get("/api/colleges/me", response_model=CollegePublicResponse)
def get_my_college(
    college: dict[str, Any] = Depends(get_current_college_admin),
) -> CollegePublicResponse:
    return serialize_college(college)


@router.put("/api/colleges/me", response_model=CollegePublicResponse)
def put_my_college(
    payload: CollegeProfileUpdate,
    college: dict[str, Any] = Depends(get_current_college_admin),
    db: Database = Depends(get_db),
) -> CollegePublicResponse:
    return update_college_profile(db, college, payload)


@router.post("/api/colleges/me/avatar", response_model=CollegePublicResponse)
def upload_college_admin_avatar(
    avatar: UploadFile = File(...),
    college: dict[str, Any] = Depends(get_current_college_admin),
    db: Database = Depends(get_db),
) -> CollegePublicResponse:
    media_url, file_id, _, _, _ = validate_and_store_image_in_db(
        db,
        avatar,
        student_id=str(college["_id"]),
        slot="college_admin_avatar",
    )
    old_file_id = college.get("avatar_file_id")
    db.colleges.update_one(
        {"_id": college["_id"]},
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
    refreshed = db.colleges.find_one({"_id": college["_id"]})
    return serialize_college(refreshed)


@router.get("/api/colleges/me/location", response_model=CollegeLocationResponse)
def get_my_college_location(
    college: dict[str, Any] = Depends(get_current_college_admin),
) -> CollegeLocationResponse:
    return get_college_location(college)


@router.put("/api/colleges/me/location", response_model=CollegeLocationResponse)
def put_my_college_location(
    payload: CollegeLocationUpdate,
    college: dict[str, Any] = Depends(get_current_college_admin),
    db: Database = Depends(get_db),
) -> CollegeLocationResponse:
    return update_college_location(db, college, payload)


# College Admin — Student Management (strictly scoped to admin's college)
@router.post(
    "/api/college/students",
    response_model=StudentPublicResponse,
    status_code=status.HTTP_201_CREATED,
)
def admin_create_student(
    payload: CollegeStudentCreateRequest,
    college: dict[str, Any] = Depends(get_current_college_admin),
    db: Database = Depends(get_db),
) -> StudentPublicResponse:
    return create_student_for_college(db, college, payload)


@router.get("/api/college/students", response_model=List[StudentPublicResponse])
def admin_list_students(
    search: Optional[str] = Query(default=None),
    department: Optional[str] = Query(default=None),
    year: Optional[str] = Query(default=None),
    include_inactive: bool = Query(default=True),
    college: dict[str, Any] = Depends(get_current_college_admin),
    db: Database = Depends(get_db),
) -> List[StudentPublicResponse]:
    return list_students_for_college(
        db,
        college,
        search=search,
        department=department,
        year=year,
        include_inactive=include_inactive,
    )


@router.get("/api/college/students/{student_id}")
def admin_get_student_detail(
    student_id: str,
    college: dict[str, Any] = Depends(get_current_college_admin),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    student_doc = get_student_for_college(db, college, student_id)
    history = list_student_submissions(db, student_doc, limit=50)
    return {
        "student": serialize_student(db, student_doc).model_dump(),
        "history": [item.model_dump() for item in history],
    }


@router.put("/api/college/students/{student_id}", response_model=StudentPublicResponse)
def admin_update_student(
    student_id: str,
    payload: CollegeStudentUpdateRequest,
    college: dict[str, Any] = Depends(get_current_college_admin),
    db: Database = Depends(get_db),
) -> StudentPublicResponse:
    return update_student_for_college(db, college, student_id, payload)


@router.delete("/api/college/students/{student_id}")
def admin_delete_student(
    student_id: str,
    hard_delete: bool = Query(default=False),
    college: dict[str, Any] = Depends(get_current_college_admin),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return delete_or_deactivate_student_for_college(
        db,
        college,
        student_id,
        hard_delete=hard_delete,
    )
