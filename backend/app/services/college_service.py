from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, List, Optional

from fastapi import HTTPException, status
from pymongo import ASCENDING, DESCENDING
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.config import get_settings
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
from app.utils.security import hash_password, parse_object_id


def create_college(db: Database, payload: CollegeCreateRequest) -> CollegePublicResponse:
    if db.colleges.find_one({"college_code": payload.college_code}):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A college with this college code is already registered.",
        )
    if db.colleges.find_one({"admin_email": payload.admin_email}):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A college administrator with this email is already registered.",
        )

    now = datetime.now(timezone.utc)
    doc = {
        "college_name": payload.college_name,
        "college_code": payload.college_code,
        "college_email": payload.college_email,
        "admin_name": payload.admin_name,
        "admin_email": payload.admin_email,
        "password_hash": hash_password(payload.password),
        "address": payload.address,
        "city": payload.city,
        "state": payload.state,
        "latitude": float(payload.latitude),
        "longitude": float(payload.longitude),
        "allowed_radius_meters": float(payload.allowed_radius_meters),
        "max_gps_accuracy_meters": float(payload.max_gps_accuracy_meters)
        if payload.max_gps_accuracy_meters is not None
        else None,
        "created_at": now,
        "updated_at": now,
    }
    try:
        res = db.colleges.insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="College code or admin email already exists.",
        )
    created = db.colleges.find_one({"_id": res.inserted_id})
    return serialize_college(created)


def list_colleges_summary(db: Database) -> List[CollegeSummaryItem]:
    docs = list(db.colleges.find().sort("college_name", ASCENDING))
    return [
        CollegeSummaryItem(
            id=str(d["_id"]),
            college_name=d["college_name"],
            college_code=d["college_code"],
            city=d["city"],
            state=d["state"],
            allowed_radius_meters=float(d.get("allowed_radius_meters", 300.0)),
        )
        for d in docs
    ]


def update_college_profile(
    db: Database,
    college: dict[str, Any],
    payload: CollegeProfileUpdate,
) -> CollegePublicResponse:
    updates = payload.model_dump(exclude_none=True)
    if not updates:
        return serialize_college(college)

    updates["updated_at"] = datetime.now(timezone.utc)
    db.colleges.update_one({"_id": college["_id"]}, {"$set": updates})
    refreshed = db.colleges.find_one({"_id": college["_id"]})
    if "college_name" in updates:
        db.students.update_many(
            {"college_id": college["_id"]},
            {"$set": {"institution_name": refreshed["college_name"]}},
        )
    return serialize_college(refreshed)


def get_college_location(college: dict[str, Any]) -> CollegeLocationResponse:
    custom_acc = college.get("max_gps_accuracy_meters")
    effective_acc = float(custom_acc) if custom_acc is not None else float(get_settings().MAX_GPS_ACCURACY_METERS)
    return CollegeLocationResponse(
        college_id=str(college["_id"]),
        college_name=college["college_name"],
        address=college["address"],
        city=college["city"],
        state=college["state"],
        latitude=float(college["latitude"]),
        longitude=float(college["longitude"]),
        allowed_radius_meters=float(college.get("allowed_radius_meters", 300.0)),
        max_gps_accuracy_meters=effective_acc,
        updated_at=college.get("updated_at", college["created_at"]),
    )


def update_college_location(
    db: Database,
    college: dict[str, Any],
    payload: CollegeLocationUpdate,
) -> CollegeLocationResponse:
    updates: dict[str, Any] = {
        "latitude": float(payload.latitude),
        "longitude": float(payload.longitude),
        "allowed_radius_meters": float(payload.allowed_radius_meters),
        "updated_at": datetime.now(timezone.utc),
    }
    if payload.max_gps_accuracy_meters is not None:
        updates["max_gps_accuracy_meters"] = float(payload.max_gps_accuracy_meters)
    if payload.address is not None:
        updates["address"] = payload.address.strip()
    if payload.city is not None:
        updates["city"] = payload.city.strip()
    if payload.state is not None:
        updates["state"] = payload.state.strip()

    db.colleges.update_one({"_id": college["_id"]}, {"$set": updates})
    refreshed = db.colleges.find_one({"_id": college["_id"]})
    return get_college_location(refreshed)


def create_student_for_college(
    db: Database,
    college: dict[str, Any],
    payload: CollegeStudentCreateRequest,
) -> StudentPublicResponse:
    if db.students.find_one({"email": payload.email}):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A student with this email address already exists.",
        )
    if db.students.find_one({"student_id": payload.student_id}):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This Student ID / Register Number is already registered.",
        )

    now = datetime.now(timezone.utc)
    doc = {
        "full_name": payload.full_name,
        "student_id": payload.student_id,
        "email": payload.email,
        "password_hash": hash_password(payload.password),
        "college_id": college["_id"],
        "institution_name": college["college_name"],
        "institution_type": payload.institution_type,
        "department_or_class": payload.department_or_class,
        "year_or_class": payload.year_or_class,
        "city": payload.city,
        "state": payload.state,
        "avatar_url": payload.avatar_url or "",
        "total_points": 0,
        "completed_activities": 0,
        "is_active": True,
        "is_demo": False,
        "created_at": now,
        "updated_at": now,
    }
    try:
        res = db.students.insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Student email or Student ID already exists.",
        )

    created = db.students.find_one({"_id": res.inserted_id})
    return serialize_student(db, created)


def list_students_for_college(
    db: Database,
    college: dict[str, Any],
    search: Optional[str] = None,
    department: Optional[str] = None,
    year: Optional[str] = None,
    include_inactive: bool = True,
) -> List[StudentPublicResponse]:
    query: dict[str, Any] = {"college_id": college["_id"]}
    if not include_inactive:
        query["is_active"] = {"$ne": False}
    if department and department != "All":
        query["department_or_class"] = department
    if year and year != "All":
        query["year_or_class"] = year
    if search and search.strip():
        q = search.strip()
        query["$or"] = [
            {"full_name": {"$regex": q, "$options": "i"}},
            {"student_id": {"$regex": q, "$options": "i"}},
            {"email": {"$regex": q, "$options": "i"}},
        ]

    docs = list(
        db.students.find(query).sort(
            [("total_points", DESCENDING), ("completed_activities", DESCENDING), ("full_name", ASCENDING)]
        )
    )
    return [serialize_student(db, d) for d in docs]


def get_student_for_college(
    db: Database,
    college: dict[str, Any],
    student_record_id: str,
) -> dict[str, Any]:
    oid = parse_object_id(student_record_id, "student ID")
    doc = db.students.find_one({"_id": oid})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")
    if doc.get("college_id") != college["_id"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You cannot access or manage students from another college.",
        )
    return doc


def update_student_for_college(
    db: Database,
    college: dict[str, Any],
    student_record_id: str,
    payload: CollegeStudentUpdateRequest,
) -> StudentPublicResponse:
    existing = get_student_for_college(db, college, student_record_id)
    updates = payload.model_dump(exclude_none=True)
    if "password" in updates:
        raw_pw = updates.pop("password")
        updates["password_hash"] = hash_password(raw_pw)

    if updates:
        updates["updated_at"] = datetime.now(timezone.utc)
        db.students.update_one({"_id": existing["_id"]}, {"$set": updates})

    refreshed = db.students.find_one({"_id": existing["_id"]})
    return serialize_student(db, refreshed)


def delete_or_deactivate_student_for_college(
    db: Database,
    college: dict[str, Any],
    student_record_id: str,
    hard_delete: bool = False,
) -> dict[str, Any]:
    existing = get_student_for_college(db, college, student_record_id)
    if hard_delete:
        db.students.delete_one({"_id": existing["_id"]})
        return {"message": "Student account deleted permanently.", "student_id": student_record_id}

    db.students.update_one(
        {"_id": existing["_id"]},
        {"$set": {"is_active": False, "updated_at": datetime.now(timezone.utc)}},
    )
    return {"message": "Student account deactivated.", "student_id": student_record_id}
