from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from bson import ObjectId
from fastapi import HTTPException, status
from pymongo.database import Database

from app.config import get_settings
from app.services.gps_service import haversine_distance_meters


def _expire_stale_locks(db: Database, college_oid: Optional[ObjectId] = None) -> None:
    now = datetime.now(timezone.utc)
    query: dict[str, Any] = {"status": "active", "expires_at": {"$lte": now}}
    if college_oid is not None:
        query["college_id"] = college_oid
    db.location_locks.update_many(query, {"$set": {"status": "expired", "released_at": now}})


def _format_remaining(seconds: int) -> str:
    mins, secs = divmod(max(0, seconds), 60)
    return f"{mins:02d}:{secs:02d}"


def serialize_lock(doc: dict[str, Any]) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    expires_at = doc["expires_at"]
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    remaining = max(0, int((expires_at - now).total_seconds()))
    return {
        "id": str(doc["_id"]),
        "student_id": str(doc["student_id"]),
        "activity_id": str(doc["activity_id"]) if doc.get("activity_id") else None,
        "latitude": float(doc["latitude"]),
        "longitude": float(doc["longitude"]),
        "radius_meters": float(doc.get("radius_meters", 10.0)),
        "status": doc["status"],
        "created_at": doc["created_at"],
        "expires_at": expires_at,
        "remaining_seconds": remaining,
        "window_minutes": int(doc.get("window_minutes", 30)),
    }


def check_spot_available_for_student(
    db: Database,
    *,
    student_oid: ObjectId,
    college_oid: ObjectId,
    latitude: float,
    longitude: float,
) -> None:
    """Reject if another student currently has an active 10m reservation around this location."""
    _expire_stale_locks(db, college_oid)
    now = datetime.now(timezone.utc)
    settings = get_settings()
    default_lock_radius = float(settings.LOCATION_LOCK_RADIUS_METERS)

    other_locks = list(
        db.location_locks.find(
            {
                "college_id": college_oid,
                "status": "active",
                "student_id": {"$ne": student_oid},
                "expires_at": {"$gt": now},
            }
        )
    )

    for lock in other_locks:
        lock_radius = float(lock.get("radius_meters", default_lock_radius))
        dist = haversine_distance_meters(
            float(lock["latitude"]),
            float(lock["longitude"]),
            float(latitude),
            float(longitude),
        )
        if dist <= lock_radius:
            exp = lock["expires_at"]
            if exp.tzinfo is None:
                exp = exp.replace(tzinfo=timezone.utc)
            rem = max(1, int((exp - now).total_seconds()))
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"This {int(lock_radius)}m campus spot is currently frozen by another student "
                    f"completing their Before-to-After activity ({_format_remaining(rem)} remaining). "
                    f"Please select another spot more than {int(lock_radius)}m away or wait until their session ends."
                ),
            )


def acquire_before_location_lock(
    db: Database,
    *,
    student: dict[str, Any],
    latitude: float,
    longitude: float,
    activity_id: Optional[str] = None,
) -> dict[str, Any]:
    """Freeze a 10m radius around the student's Before capture for 30 minutes."""
    college_oid = student.get("college_id")
    if not isinstance(college_oid, ObjectId):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Student is not linked to a registered college.",
        )

    college = db.colleges.find_one({"_id": college_oid})
    if not college:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="College not found.")

    allowed_radius = float(college.get("allowed_radius_meters", 300.0))
    dist_campus = haversine_distance_meters(
        float(college["latitude"]),
        float(college["longitude"]),
        float(latitude),
        float(longitude),
    )
    if dist_campus > allowed_radius:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Cannot reserve Before Activity spot: capture is {dist_campus:.1f}m from campus "
                f"(allowed campus radius is {allowed_radius:.0f}m)."
            ),
        )

    check_spot_available_for_student(
        db,
        student_oid=student["_id"],
        college_oid=college_oid,
        latitude=float(latitude),
        longitude=float(longitude),
    )

    now = datetime.now(timezone.utc)
    settings = get_settings()
    window_minutes = int(settings.BEFORE_AFTER_MAX_MINUTES)
    lock_radius = float(settings.LOCATION_LOCK_RADIUS_METERS)
    expires_at = now + timedelta(minutes=window_minutes)

    # Release any previous active lock held by this same student (e.g., on retake)
    db.location_locks.update_many(
        {"student_id": student["_id"], "status": "active"},
        {"$set": {"status": "released", "released_at": now}},
    )

    act_oid = ObjectId(activity_id) if activity_id and ObjectId.is_valid(activity_id) else None
    doc = {
        "student_id": student["_id"],
        "student_name": student.get("full_name", "Student"),
        "college_id": college_oid,
        "activity_id": act_oid,
        "latitude": float(latitude),
        "longitude": float(longitude),
        "radius_meters": lock_radius,
        "window_minutes": window_minutes,
        "status": "active",
        "created_at": now,
        "expires_at": expires_at,
    }
    res = db.location_locks.insert_one(doc)
    saved = db.location_locks.find_one({"_id": res.inserted_id})
    return serialize_lock(saved)


def get_active_locks_for_student(db: Database, *, student: dict[str, Any]) -> dict[str, Any]:
    """Return the authenticated student's active 10m lock and peer frozen spots on their campus."""
    college_oid = student.get("college_id")
    if isinstance(college_oid, ObjectId):
        _expire_stale_locks(db, college_oid)
    now = datetime.now(timezone.utc)

    my_doc = db.location_locks.find_one(
        {"student_id": student["_id"], "status": "active", "expires_at": {"$gt": now}}
    )

    other_spots: list[dict[str, Any]] = []
    if isinstance(college_oid, ObjectId):
        peers = db.location_locks.find(
            {
                "college_id": college_oid,
                "status": "active",
                "student_id": {"$ne": student["_id"]},
                "expires_at": {"$gt": now},
            }
        )
        for p in peers:
            exp = p["expires_at"]
            if exp.tzinfo is None:
                exp = exp.replace(tzinfo=timezone.utc)
            other_spots.append(
                {
                    "latitude": float(p["latitude"]),
                    "longitude": float(p["longitude"]),
                    "radius_meters": float(p.get("radius_meters", 10.0)),
                    "remaining_seconds": max(0, int((exp - now).total_seconds())),
                }
            )

    return {
        "my_lock": serialize_lock(my_doc) if my_doc else None,
        "frozen_peer_spots": other_spots,
    }


def release_student_lock(
    db: Database,
    *,
    student_oid: ObjectId,
    target_status: str = "released",
) -> int:
    now = datetime.now(timezone.utc)
    res = db.location_locks.update_many(
        {"student_id": student_oid, "status": "active"},
        {"$set": {"status": target_status, "released_at": now}},
    )
    return int(res.modified_count)
