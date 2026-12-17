from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from bson import ObjectId
from fastapi import HTTPException, UploadFile, status
from pymongo.database import Database

from app.config import get_settings
from app.schemas.activity import SubmissionResponse
from app.services.activity_service import get_activity_doc
from app.services.ai_verification_service import analyze_before_after_images
from app.services.gps_service import verify_gps_captures
from app.services.history_service import serialize_submission
from app.services.points_service import award_points_for_approved_submission
from app.utils.image_storage import validate_and_save_submission_image
from app.utils.security import parse_object_id


def _parse_iso_timestamp(raw_ts: str, label: str) -> datetime:
    try:
        cleaned = raw_ts.strip()
        if cleaned.endswith("Z"):
            cleaned = cleaned[:-1] + "+00:00"
        dt = datetime.fromisoformat(cleaned)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid {label} capture timestamp.",
        )


def _resolve_upload_path(relative_url: str) -> Path:
    filename = Path(relative_url).name
    return get_settings().UPLOAD_DIR / filename


def create_camera_submission(
    db: Database,
    *,
    student: dict[str, Any],
    activity_id: str,
    description: str,
    before_image: UploadFile,
    after_image: UploadFile,
    before_latitude: float,
    before_longitude: float,
    before_accuracy: Optional[float],
    before_timestamp: str,
    after_latitude: float,
    after_longitude: float,
    after_accuracy: Optional[float],
    after_timestamp: str,
) -> SubmissionResponse:
    """Orchestrate full GPS + Groq Qwen AI + automatic approval & point awarding workflow."""
    cleaned_desc = (description or "").strip()
    if len(cleaned_desc) < 5 or len(cleaned_desc) > 500:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please enter a short description between 5 and 500 characters.",
        )

    # 1. Resolve student's registered college
    college_oid = student.get("college_id")
    if not isinstance(college_oid, ObjectId):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Your student account is not linked to a registered college.",
        )
    college = db.colleges.find_one({"_id": college_oid})
    if not college:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Registered college record could not be found.",
        )

    # 2. Validate activity and timestamps
    activity = get_activity_doc(db, activity_id)
    before_dt = _parse_iso_timestamp(before_timestamp, "Before Activity")
    after_dt = _parse_iso_timestamp(after_timestamp, "After Activity")

    # 3. Validate and persist both camera photographs
    before_url, before_hash, before_path = validate_and_save_submission_image(before_image)
    try:
        after_url, after_hash, after_path = validate_and_save_submission_image(after_image)
    except Exception:
        Path(before_path).unlink(missing_ok=True)
        raise

    if before_hash == after_hash:
        Path(before_path).unlink(missing_ok=True)
        Path(after_path).unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Before Activity and After Activity photographs must be two distinct captures.",
        )

    # 4. Prevent duplicate submissions reusing previously rewarded/pending photos
    duplicate = db.submissions.find_one(
        {
            "student_id": student["_id"],
            "image_hashes": {"$in": [before_hash, after_hash]},
            "verification_status": {"$in": ["Approved", "Pending Retry"]},
        }
    )
    if duplicate:
        Path(before_path).unlink(missing_ok=True)
        Path(after_path).unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Duplicate submission detected: one of these captured photographs was already submitted.",
        )

    # 5. Perform backend Haversine GPS verification against registered college location
    allowed_radius = float(college.get("allowed_radius_meters", 300.0))
    gps_result = verify_gps_captures(
        college_lat=float(college["latitude"]),
        college_lon=float(college["longitude"]),
        allowed_radius_meters=allowed_radius,
        before_lat=before_latitude,
        before_lon=before_longitude,
        before_accuracy=before_accuracy,
        before_timestamp=before_dt,
        after_lat=after_latitude,
        after_lon=after_longitude,
        after_accuracy=after_accuracy,
        after_timestamp=after_dt,
    )

    now = datetime.now(timezone.utc)
    college_snapshot = {
        "college_name": college["college_name"],
        "latitude": float(college["latitude"]),
        "longitude": float(college["longitude"]),
        "allowed_radius_meters": allowed_radius,
    }

    submission_doc: dict[str, Any] = {
        "student_id": student["_id"],
        "student_name_snapshot": student["full_name"],
        "college_id": college["_id"],
        "activity_id": activity["_id"],
        "activity_name_snapshot": activity["activity_name"],
        "description": cleaned_desc,
        "before_image_url": before_url,
        "after_image_url": after_url,
        "image_hashes": [before_hash, after_hash],
        "before_latitude": float(before_latitude),
        "before_longitude": float(before_longitude),
        "before_accuracy": before_accuracy,
        "before_timestamp": before_dt,
        "after_latitude": float(after_latitude),
        "after_longitude": float(after_longitude),
        "after_accuracy": after_accuracy,
        "after_timestamp": after_dt,
        "college_distance_before": gps_result.college_distance_before,
        "college_distance_after": gps_result.college_distance_after,
        "distance_between_captures": gps_result.distance_between_captures,
        "college_snapshot": college_snapshot,
        "gps_verification_status": gps_result.status,
        "gps_verification_reason": gps_result.reason,
        "ai_model": None,
        "ai_verification_result": None,
        "cleanliness_improvement_score": None,
        "verification_status": gps_result.status,
        "rejection_reason": gps_result.reason,
        "points_awarded": 0,
        "points_credited": False,
        "points_transaction_id": None,
        "created_at": now,
        "verified_at": now if gps_result.status == "Failed Verification" else None,
    }

    # 6. If GPS verification failed, save and return immediately without calling AI or awarding points
    if not gps_result.passed:
        res = db.submissions.insert_one(submission_doc)
        created = db.submissions.find_one({"_id": res.inserted_id})
        return serialize_submission(db, created)

    # 7. GPS passed -> invoke Groq Qwen vision analysis
    gps_summary = (
        f"Before distance from campus: {gps_result.college_distance_before:.1f} m; "
        f"After distance from campus: {gps_result.college_distance_after:.1f} m; "
        f"Distance between captures: {gps_result.distance_between_captures:.1f} m (Allowed radius: {allowed_radius:.0f} m)."
    )
    ai_outcome = analyze_before_after_images(
        before_image_path=Path(before_path),
        after_image_path=Path(after_path),
        activity=activity,
        description=cleaned_desc,
        college_name=college["college_name"],
        gps_summary=gps_summary,
    )

    submission_doc["ai_model"] = ai_outcome.model
    submission_doc["ai_verification_result"] = ai_outcome.evaluation
    submission_doc["cleanliness_improvement_score"] = ai_outcome.score

    if ai_outcome.retryable:
        submission_doc["verification_status"] = "Pending Retry"
        submission_doc["rejection_reason"] = ai_outcome.error_message
    elif ai_outcome.passed_rules:
        submission_doc["verification_status"] = "Approved"
        submission_doc["rejection_reason"] = None
    else:
        submission_doc["verification_status"] = "Rejected"
        submission_doc["rejection_reason"] = ai_outcome.error_message or "AI verification criteria were not met."
        submission_doc["verified_at"] = datetime.now(timezone.utc)

    res = db.submissions.insert_one(submission_doc)
    submission_oid = res.inserted_id

    # 8. If automatically approved, credit points exactly once via points_service
    if submission_doc["verification_status"] == "Approved":
        award_points_for_approved_submission(
            db,
            submission_oid=submission_oid,
            student_oid=student["_id"],
            points=int(activity["points"]),
        )

    final_doc = db.submissions.find_one({"_id": submission_oid})
    return serialize_submission(db, final_doc)


def retry_submission_ai_verification(
    db: Database,
    *,
    student: dict[str, Any],
    submission_id: str,
) -> SubmissionResponse:
    """Safely retry Groq AI verification for a Pending Retry submission without duplicating records."""
    oid = parse_object_id(submission_id, "submission ID")
    doc = db.submissions.find_one({"_id": oid})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Submission not found.")
    if doc["student_id"] != student["_id"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to retry this submission.")
    if doc.get("points_credited") or doc["verification_status"] == "Approved":
        return serialize_submission(db, doc)
    if doc["verification_status"] != "Pending Retry" or doc.get("gps_verification_status") != "Passed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only submissions in 'Pending Retry' with passed GPS verification can be retried.",
        )

    activity = db.activities.find_one({"_id": doc["activity_id"]})
    college = db.colleges.find_one({"_id": doc["college_id"]})
    if not activity or not college:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Activity or college record missing.")

    before_path = _resolve_upload_path(doc["before_image_url"])
    after_path = _resolve_upload_path(doc["after_image_url"])
    if not before_path.exists() or not after_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Captured photographs for this submission are no longer available on disk.",
        )

    gps_summary = (
        f"Before distance from campus: {doc.get('college_distance_before')} m; "
        f"After distance from campus: {doc.get('college_distance_after')} m; "
        f"Distance between captures: {doc.get('distance_between_captures')} m."
    )
    ai_outcome = analyze_before_after_images(
        before_image_path=before_path,
        after_image_path=after_path,
        activity=activity,
        description=doc["description"],
        college_name=college["college_name"],
        gps_summary=gps_summary,
    )

    updates: dict[str, Any] = {
        "ai_model": ai_outcome.model,
        "ai_verification_result": ai_outcome.evaluation,
        "cleanliness_improvement_score": ai_outcome.score,
    }
    if ai_outcome.retryable:
        updates["verification_status"] = "Pending Retry"
        updates["rejection_reason"] = ai_outcome.error_message
    elif ai_outcome.passed_rules:
        updates["verification_status"] = "Approved"
        updates["rejection_reason"] = None
    else:
        updates["verification_status"] = "Rejected"
        updates["rejection_reason"] = ai_outcome.error_message or "AI verification criteria were not met."
        updates["verified_at"] = datetime.now(timezone.utc)

    db.submissions.update_one({"_id": oid, "points_credited": {"$ne": True}}, {"$set": updates})

    if updates["verification_status"] == "Approved":
        award_points_for_approved_submission(
            db,
            submission_oid=oid,
            student_oid=student["_id"],
            points=int(activity["points"]),
        )

    refreshed = db.submissions.find_one({"_id": oid})
    return serialize_submission(db, refreshed)
