from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from bson import ObjectId
from fastapi import HTTPException, status
from pymongo.database import Database

from app.config import get_settings
from app.schemas.college import CollegeAuthResponse, CollegeLoginRequest, CollegePublicResponse
from app.schemas.student import LoginRequest, StudentAuthResponse, StudentProfileUpdate, StudentPublicResponse
from app.services.leaderboard_service import compute_student_rank
from app.utils.security import ROLE_COLLEGE_ADMIN, ROLE_STUDENT, create_access_token, verify_password


def _effective_gps_accuracy(college: dict[str, Any]) -> float:
    custom = college.get("max_gps_accuracy_meters")
    if custom is not None:
        return float(custom)
    return float(get_settings().MAX_GPS_ACCURACY_METERS)


def serialize_college(college: dict[str, Any]) -> CollegePublicResponse:
    return CollegePublicResponse(
        id=str(college["_id"]),
        college_name=college["college_name"],
        college_code=college["college_code"],
        college_email=college["college_email"],
        admin_name=college["admin_name"],
        admin_email=college["admin_email"],
        address=college["address"],
        city=college["city"],
        state=college["state"],
        latitude=float(college["latitude"]),
        longitude=float(college["longitude"]),
        allowed_radius_meters=float(college.get("allowed_radius_meters", 300.0)),
        max_gps_accuracy_meters=_effective_gps_accuracy(college),
        avatar_url=college.get("avatar_url", ""),
        created_at=college["created_at"],
        updated_at=college.get("updated_at", college["created_at"]),
    )


def serialize_student(db: Database, student: dict[str, Any]) -> StudentPublicResponse:
    """Serialize a student document without exposing password hashes."""
    college_oid = student.get("college_id")
    college_doc = db.colleges.find_one({"_id": college_oid}) if isinstance(college_oid, ObjectId) else None
    college_name = college_doc["college_name"] if college_doc else student.get("institution_name", "Unassigned College")

    badges_earned = db.student_badges.count_documents({"student_id": student["_id"]})
    rank = compute_student_rank(db, student, college_only=bool(college_doc))

    college_location = None
    if college_doc:
        college_location = {
            "college_name": college_doc["college_name"],
            "address": college_doc["address"],
            "city": college_doc["city"],
            "state": college_doc["state"],
            "latitude": float(college_doc["latitude"]),
            "longitude": float(college_doc["longitude"]),
            "allowed_radius_meters": float(college_doc.get("allowed_radius_meters", 300.0)),
            "max_gps_accuracy_meters": _effective_gps_accuracy(college_doc),
        }

    return StudentPublicResponse(
        id=str(student["_id"]),
        full_name=student["full_name"],
        student_id=student["student_id"],
        email=student["email"],
        college_id=str(college_oid) if college_oid else "",
        college_name=college_name,
        institution_name=college_name,
        institution_type=student.get("institution_type", "College"),
        department_or_class=student.get("department_or_class", ""),
        year_or_class=student.get("year_or_class", ""),
        city=student.get("city", ""),
        state=student.get("state", ""),
        avatar_url=student.get("avatar_url", ""),
        total_points=int(student.get("total_points", 0)),
        completed_activities=int(student.get("completed_activities", 0)),
        badges_earned=int(badges_earned),
        rank=rank,
        current_streak=int(student.get("current_streak", 0)),
        longest_streak=int(student.get("longest_streak", 0)),
        total_qualifying_days=int(student.get("total_qualifying_days", 0)),
        last_qualifying_date=student.get("last_qualifying_date"),
        is_active=bool(student.get("is_active", True)),
        is_demo=bool(student.get("is_demo", False)),
        account_status=student.get("account_status", "active"),
        invitation_status=_compute_effective_invitation_status(student),
        invitation_created_at=student.get("invitation_created_at"),
        invitation_sent_at=student.get("invitation_sent_at"),
        invitation_expires_at=student.get("invitation_expires_at"),
        invitation_accepted_at=student.get("invitation_accepted_at"),
        invitation_attempt_count=int(student.get("invitation_attempt_count", 0)),
        invitation_last_error=student.get("invitation_last_error"),
        college_location=college_location,
        created_at=student["created_at"],
    )


def _compute_effective_invitation_status(student: dict[str, Any]) -> Optional[str]:
    stored = student.get("invitation_status")
    if not stored:
        return None
    if stored in ("Pending", "Sent"):
        expires_at = student.get("invitation_expires_at")
        if isinstance(expires_at, datetime):
            if expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=timezone.utc)
            if expires_at <= datetime.now(timezone.utc):
                return "Expired"
    return stored


def authenticate_college_admin(db: Database, payload: CollegeLoginRequest) -> CollegeAuthResponse:
    college = db.colleges.find_one({"admin_email": payload.email})
    if not college or not verify_password(payload.password, college.get("password_hash", "")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid college administrator email or password.",
        )

    college_id_str = str(college["_id"])
    token = create_access_token(
        subject=college_id_str,
        role=ROLE_COLLEGE_ADMIN,
        college_id=college_id_str,
    )
    return CollegeAuthResponse(
        access_token=token,
        college=serialize_college(college),
    )


def authenticate_student(db: Database, payload: LoginRequest) -> StudentAuthResponse:
    student = db.students.find_one({"email": payload.email})
    if not student:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid student email or password.",
        )
    if student.get("account_status") == "pending":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account is pending activation. Please open the activation link sent to your email first.",
        )
    if not verify_password(payload.password, student.get("password_hash", "")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid student email or password.",
        )
    if not student.get("is_active", True):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your student account has been deactivated by your college administrator.",
        )

    college_id_str = str(student.get("college_id", ""))
    token = create_access_token(
        subject=str(student["_id"]),
        role=ROLE_STUDENT,
        college_id=college_id_str,
    )
    return StudentAuthResponse(
        access_token=token,
        student=serialize_student(db, student),
    )


def update_student_profile(
    db: Database,
    student: dict[str, Any],
    payload: StudentProfileUpdate,
) -> StudentPublicResponse:
    updates = payload.model_dump(exclude_none=True)
    if not updates:
        return serialize_student(db, student)

    db.students.update_one({"_id": student["_id"]}, {"$set": updates})
    refreshed = db.students.find_one({"_id": student["_id"]})
    return serialize_student(db, refreshed)
