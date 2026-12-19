from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, List, Optional

from bson import ObjectId
from fastapi import HTTPException, UploadFile, status
from pymongo.database import Database

from app.schemas.activity import SubmissionResponse
from app.services.activity_service import get_activity_doc
from app.services.ai_verification_service import AiAnalysisOutcome, analyze_before_after_images, compute_letter_grade
from app.services.gps_service import GpsVerificationResult, verify_gps_captures
from app.services.history_service import serialize_submission
from app.services.location_lock_service import check_spot_available_for_student, release_student_lock
from app.services.points_service import award_points_for_approved_submission, revoke_points_for_deleted_submission
from app.services.yolo_detection_service import YoloPairAnalysis, detect_and_annotate_pair
from app.utils.image_storage import (
    delete_media_file_from_db,
    read_image_bytes_from_db_or_disk,
    store_generated_image_in_db,
    validate_and_store_image_in_db,
)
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


def _delete_gridfs_files(db: Database, *file_ids: str) -> None:
    for fid in file_ids:
        delete_media_file_from_db(db, fid)


def _compute_awarded_points(base_points: int, score: Optional[int], final_status: str) -> int:
    """Award full marks for complete cleanups (>=80), proportional marks for partial cleanups (60-79), else 0."""
    if final_status != "Approved":
        return 0
    if score is None or score >= 80:
        return int(base_points)
    return max(1, round(int(base_points) * (float(score) / 100.0)))


def _build_verification_checks(
    *,
    gps_result: GpsVerificationResult,
    yolo_outcome: Optional[YoloPairAnalysis] = None,
    ai_outcome: Optional[AiAnalysisOutcome],
    activity: dict[str, Any],
    final_status: str,
    awarded_points: int = 0,
) -> List[dict[str, str]]:
    """Build explicit backend verification step results for transparent UI display."""
    checks: List[dict[str, str]] = []

    if gps_result.passed:
        checks.append(
            {
                "key": "location",
                "label": "College Location & GPS Check",
                "status": "passed",
                "detail": (
                    f"Before ({gps_result.college_distance_before} m) and After ({gps_result.college_distance_after} m) "
                    f"are inside the {int(gps_result.allowed_radius_meters)} m campus zone, within {int(gps_result.max_accuracy_meters)} m GPS accuracy limit, and {gps_result.distance_between_captures} m apart."
                ),
            }
        )
    else:
        checks.append(
            {
                "key": "location",
                "label": "College Location & GPS Check",
                "status": "failed",
                "detail": gps_result.reason or "GPS verification failed.",
            }
        )
        checks.append(
            {
                "key": "activity_match",
                "label": "Activity Image Verification",
                "status": "skipped",
                "detail": "Skipped because location verification did not pass.",
            }
        )
        checks.append(
            {
                "key": "comparison",
                "label": "Before & After Comparison",
                "status": "skipped",
                "detail": "Skipped because location verification did not pass.",
            }
        )
        checks.append(
            {
                "key": "decision",
                "label": "Final Verification Decision",
                "status": "failed",
                "detail": "Verification failed at GPS geofence check. Zero points awarded.",
            }
        )
        return checks

    if yolo_outcome is not None:
        if yolo_outcome.success:
            comp = yolo_outcome.comparison or {}
            checks.append(
                {
                    "key": "yolo_detection",
                    "label": f"YOLO Object Detection ({yolo_outcome.model_name})",
                    "status": "passed",
                    "detail": comp.get("summary")
                    or f"Detected {len(yolo_outcome.before_detections)} BEFORE and {len(yolo_outcome.after_detections)} AFTER objects.",
                }
            )
        else:
            checks.append(
                {
                    "key": "yolo_detection",
                    "label": f"YOLO Object Detection ({yolo_outcome.model_name})",
                    "status": "pending",
                    "detail": yolo_outcome.error_message or "YOLO detection skipped cleanly.",
                }
            )

    if ai_outcome is None or not ai_outcome.success:
        checks.append(
            {
                "key": "activity_match",
                "label": "Activity Image Verification",
                "status": "pending",
                "detail": (ai_outcome.error_message if ai_outcome else "AI verification could not be completed."),
            }
        )
        checks.append(
            {
                "key": "comparison",
                "label": "Before & After Comparison",
                "status": "pending",
                "detail": "Awaiting retryable AI comparison.",
            }
        )
        checks.append(
            {
                "key": "decision",
                "label": "Final Verification Decision",
                "status": "pending",
                "detail": "Saved as Pending Retry. Zero points awarded until verified.",
            }
        )
        return checks

    # AI responded with validated structured JSON
    if ai_outcome.activity_match:
        checks.append(
            {
                "key": "activity_match",
                "label": "Activity Image Verification",
                "status": "passed",
                "detail": f"Confirmed visual evidence matches '{activity['activity_name']}'.",
            }
        )
    else:
        detected = (ai_outcome.evaluation or {}).get("detected_activity", "unrelated scene")
        checks.append(
            {
                "key": "activity_match",
                "label": "Activity Image Verification",
                "status": "failed",
                "detail": f"Images do not match '{activity['activity_name']}' (detected: {detected}).",
            }
        )

    comp_label = "Before & After Cleaning Comparison" if ai_outcome.is_cleaning else "Activity Evidence Evaluation"
    if ai_outcome.retryable:
        checks.append(
            {
                "key": "comparison",
                "label": comp_label,
                "status": "pending",
                "detail": ai_outcome.error_message or "Images unclear; retry recommended.",
            }
        )
    elif ai_outcome.passed_rules:
        checks.append(
            {
                "key": "comparison",
                "label": comp_label,
                "status": "passed",
                "detail": f"Score {ai_outcome.score}/100 with matching location and {ai_outcome.evidence_quality} evidence quality.",
            }
        )
    else:
        checks.append(
            {
                "key": "comparison",
                "label": comp_label,
                "status": "failed",
                "detail": ai_outcome.error_message or "Before-and-after verification criteria not met.",
            }
        )

    grade_label = compute_letter_grade(ai_outcome.score) if ai_outcome else "N/A"
    base_pts = int(activity["points"])
    checks.append(
        {
            "key": "decision",
            "label": "Final Verification Decision",
            "status": "passed" if final_status == "Approved" else "pending" if final_status == "Pending Retry" else "failed",
            "detail": (
                (
                    f"Automatically approved — Grade {grade_label} ({ai_outcome.score}/100): Full +{awarded_points}/{base_pts} points awarded."
                    if awarded_points >= base_pts
                    else f"Partial completion approved — Grade {grade_label} ({ai_outcome.score}/100): Proportional +{awarded_points}/{base_pts} points awarded."
                )
                if final_status == "Approved"
                else "Pending retryable AI evaluation (0 points awarded)."
                if final_status == "Pending Retry"
                else f"Rejected — Grade {grade_label} (0 points awarded)."
            ),
        }
    )
    return checks


def _run_yolo_and_store_annotations(
    db: Database,
    *,
    student_id_str: str,
    before_bytes: bytes,
    after_bytes: bytes,
    activity: dict[str, Any],
) -> tuple[YoloPairAnalysis, Optional[str], Optional[str], Optional[str], Optional[str]]:
    yolo_outcome = detect_and_annotate_pair(
        before_bytes=before_bytes,
        after_bytes=after_bytes,
        activity=activity,
    )
    before_yolo_url = None
    before_yolo_file_id = None
    after_yolo_url = None
    after_yolo_file_id = None
    if yolo_outcome.success and yolo_outcome.before_annotated_bytes and yolo_outcome.after_annotated_bytes:
        before_yolo_url, before_yolo_file_id = store_generated_image_in_db(
            db,
            image_bytes=yolo_outcome.before_annotated_bytes,
            student_id=student_id_str,
            slot="before_yolo",
        )
        after_yolo_url, after_yolo_file_id = store_generated_image_in_db(
            db,
            image_bytes=yolo_outcome.after_annotated_bytes,
            student_id=student_id_str,
            slot="after_yolo",
        )
    return yolo_outcome, before_yolo_url, before_yolo_file_id, after_yolo_url, after_yolo_file_id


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
    """Orchestrate DB GridFS image storage, GPS geofence check, Qwen AI analysis, and auto-awarding."""
    cleaned_desc = (description or "").strip()
    if len(cleaned_desc) < 5 or len(cleaned_desc) > 500:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please enter a short description between 5 and 500 characters.",
        )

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

    activity = get_activity_doc(db, activity_id)
    before_dt = _parse_iso_timestamp(before_timestamp, "Before Activity")
    after_dt = _parse_iso_timestamp(after_timestamp, "After Activity")

    # 1. Validate and store BOTH camera photographs directly inside MongoDB Atlas (GridFS)
    student_id_str = str(student["_id"])
    before_url, before_file_id, before_hash, before_bytes, before_mime = validate_and_store_image_in_db(
        db,
        before_image,
        student_id=student_id_str,
        slot="before",
    )
    try:
        after_url, after_file_id, after_hash, after_bytes, after_mime = validate_and_store_image_in_db(
            db,
            after_image,
            student_id=student_id_str,
            slot="after",
        )
    except Exception:
        _delete_gridfs_files(db, before_file_id)
        raise

    if before_hash == after_hash:
        _delete_gridfs_files(db, before_file_id, after_file_id)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Before Activity and After Activity photographs must be two distinct captures.",
        )

    # 2. Prevent duplicate submissions reusing already-rewarded or pending photos
    duplicate = db.submissions.find_one(
        {
            "student_id": student["_id"],
            "image_hashes": {"$in": [before_hash, after_hash]},
            "verification_status": {"$in": ["Approved", "Pending Retry"]},
        }
    )
    if duplicate:
        _delete_gridfs_files(db, before_file_id, after_file_id)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Duplicate submission detected: one of these captured photographs was already submitted.",
        )

    # 2b. Reject if another student currently freezes this 10m campus spot
    if before_latitude is not None and before_longitude is not None:
        try:
            check_spot_available_for_student(
                db,
                student_oid=student["_id"],
                college_oid=college_oid,
                latitude=float(before_latitude),
                longitude=float(before_longitude),
            )
        except HTTPException:
            _delete_gridfs_files(db, before_file_id, after_file_id)
            raise

    # 3. Perform backend Haversine GPS verification against registered college location
    allowed_radius = float(college.get("allowed_radius_meters", 300.0))
    custom_acc = college.get("max_gps_accuracy_meters")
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
        max_accuracy_meters=float(custom_acc) if custom_acc is not None else None,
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
        "before_file_id": before_file_id,
        "after_file_id": after_file_id,
        "before_image_url": before_url,
        "after_image_url": after_url,
        "image_hashes": [before_hash, after_hash],
        "before_latitude": float(before_latitude) if before_latitude is not None else 0.0,
        "before_longitude": float(before_longitude) if before_longitude is not None else 0.0,
        "before_accuracy": before_accuracy,
        "before_timestamp": before_dt,
        "after_latitude": float(after_latitude) if after_latitude is not None else 0.0,
        "after_longitude": float(after_longitude) if after_longitude is not None else 0.0,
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
        "improvement_score": None,
        "activity_verification_score": None,
        "verification_status": gps_result.status,
        "verification_checks": [],
        "rejection_reason": gps_result.reason,
        "points_awarded": 0,
        "points_credited": False,
        "points_transaction_id": None,
        "created_at": now,
        "verified_at": now if not gps_result.passed else None,
    }

    # 4. Stop before AI if GPS verification failed
    if not gps_result.passed:
        release_student_lock(db, student_oid=student["_id"], target_status="released")
        submission_doc["verification_checks"] = _build_verification_checks(
            gps_result=gps_result,
            ai_outcome=None,
            activity=activity,
            final_status="Failed Verification",
        )
        res = db.submissions.insert_one(submission_doc)
        created = db.submissions.find_one({"_id": res.inserted_id})
        return serialize_submission(db, created)

    # 5. GPS passed -> run YOLO object detection + store annotated photos -> Groq Qwen vision
    yolo_outcome, before_yolo_url, before_yolo_file_id, after_yolo_url, after_yolo_file_id = (
        _run_yolo_and_store_annotations(
            db,
            student_id_str=student_id_str,
            before_bytes=before_bytes,
            after_bytes=after_bytes,
            activity=activity,
        )
    )
    submission_doc["before_yolo_file_id"] = before_yolo_file_id
    submission_doc["after_yolo_file_id"] = after_yolo_file_id
    submission_doc["before_annotated_image_url"] = before_yolo_url
    submission_doc["after_annotated_image_url"] = after_yolo_url
    submission_doc["yolo_model"] = yolo_outcome.model_name
    submission_doc["yolo_detection_result"] = yolo_outcome.to_metadata_dict()

    gps_summary = (
        f"Before distance from campus: {gps_result.college_distance_before:.1f} m; "
        f"After distance from campus: {gps_result.college_distance_after:.1f} m; "
        f"Distance between captures: {gps_result.distance_between_captures:.1f} m (Allowed radius: {allowed_radius:.0f} m)."
    )
    ai_outcome = analyze_before_after_images(
        before_bytes=before_bytes,
        after_bytes=after_bytes,
        before_mime=before_mime,
        after_mime=after_mime,
        activity=activity,
        description=cleaned_desc,
        college_name=college["college_name"],
        gps_summary=gps_summary,
        yolo_summary=yolo_outcome.to_metadata_dict(),
    )

    submission_doc["ai_model"] = ai_outcome.model
    submission_doc["ai_verification_result"] = ai_outcome.evaluation
    if ai_outcome.is_cleaning:
        submission_doc["cleanliness_improvement_score"] = ai_outcome.score
        submission_doc["improvement_score"] = ai_outcome.score
    else:
        submission_doc["activity_verification_score"] = ai_outcome.score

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

    awarded_pts = _compute_awarded_points(
        int(activity["points"]),
        ai_outcome.score,
        submission_doc["verification_status"],
    )
    submission_doc["verification_checks"] = _build_verification_checks(
        gps_result=gps_result,
        yolo_outcome=yolo_outcome,
        ai_outcome=ai_outcome,
        activity=activity,
        final_status=submission_doc["verification_status"],
        awarded_points=awarded_pts,
    )

    res = db.submissions.insert_one(submission_doc)
    submission_oid = res.inserted_id

    if submission_doc["verification_status"] == "Approved" and awarded_pts > 0:
        award_points_for_approved_submission(
            db,
            submission_oid=submission_oid,
            student_oid=student["_id"],
            points=awarded_pts,
        )

    # Release the student's exclusive 10m Before-to-After spot reservation once submission completes
    release_student_lock(db, student_oid=student["_id"], target_status="completed")

    final_doc = db.submissions.find_one({"_id": submission_oid})
    return serialize_submission(db, final_doc)


def retry_submission_ai_verification(
    db: Database,
    *,
    student: dict[str, Any],
    submission_id: str,
) -> SubmissionResponse:
    """Safely retry AI verification for a Pending Retry submission stored in MongoDB."""
    oid = parse_object_id(submission_id, "submission ID")
    doc = db.submissions.find_one({"_id": oid})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Submission not found.")
    if doc["student_id"] != student["_id"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to retry this submission.")
    if doc.get("points_credited") or doc["verification_status"] == "Approved":
        return serialize_submission(db, doc)
    if doc["verification_status"] != "Pending Retry":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only submissions in 'Pending Retry' status can be retried.",
        )

    activity = db.activities.find_one({"_id": doc["activity_id"]})
    college = db.colleges.find_one({"_id": doc["college_id"]})
    if not activity or not college:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Activity or college record missing.")

    allowed_radius = float(college.get("allowed_radius_meters", 300.0))
    custom_acc = college.get("max_gps_accuracy_meters")
    gps_result = verify_gps_captures(
        college_lat=float(college["latitude"]),
        college_lon=float(college["longitude"]),
        allowed_radius_meters=allowed_radius,
        before_lat=float(doc["before_latitude"]),
        before_lon=float(doc["before_longitude"]),
        before_accuracy=doc.get("before_accuracy"),
        before_timestamp=doc["before_timestamp"],
        after_lat=float(doc["after_latitude"]),
        after_lon=float(doc["after_longitude"]),
        after_accuracy=doc.get("after_accuracy"),
        after_timestamp=doc["after_timestamp"],
        max_accuracy_meters=float(custom_acc) if custom_acc is not None else None,
    )

    if not gps_result.passed:
        checks = _build_verification_checks(
            gps_result=gps_result,
            ai_outcome=None,
            activity=activity,
            final_status="Failed Verification",
        )
        db.submissions.update_one(
            {"_id": oid, "points_credited": {"$ne": True}},
            {
                "$set": {
                    "gps_verification_status": gps_result.status,
                    "gps_verification_reason": gps_result.reason,
                    "verification_status": gps_result.status,
                    "rejection_reason": gps_result.reason,
                    "verification_checks": checks,
                    "verified_at": datetime.now(timezone.utc),
                }
            },
        )
        return serialize_submission(db, db.submissions.find_one({"_id": oid}))

    before_bytes, before_mime = read_image_bytes_from_db_or_disk(
        db,
        file_id=doc.get("before_file_id"),
        image_url=doc["before_image_url"],
    )
    after_bytes, after_mime = read_image_bytes_from_db_or_disk(
        db,
        file_id=doc.get("after_file_id"),
        image_url=doc["after_image_url"],
    )

    yolo_outcome, before_yolo_url, before_yolo_file_id, after_yolo_url, after_yolo_file_id = (
        _run_yolo_and_store_annotations(
            db,
            student_id_str=str(student["_id"]),
            before_bytes=before_bytes,
            after_bytes=after_bytes,
            activity=activity,
        )
    )

    gps_summary = (
        f"Before distance from campus: {gps_result.college_distance_before:.1f} m; "
        f"After distance from campus: {gps_result.college_distance_after:.1f} m; "
        f"Distance between captures: {gps_result.distance_between_captures:.1f} m."
    )
    ai_outcome = analyze_before_after_images(
        before_bytes=before_bytes,
        after_bytes=after_bytes,
        before_mime=before_mime,
        after_mime=after_mime,
        activity=activity,
        description=doc["description"],
        college_name=college["college_name"],
        gps_summary=gps_summary,
        yolo_summary=yolo_outcome.to_metadata_dict(),
    )

    updates: dict[str, Any] = {
        "gps_verification_status": "Passed",
        "gps_verification_reason": None,
        "before_yolo_file_id": before_yolo_file_id,
        "after_yolo_file_id": after_yolo_file_id,
        "before_annotated_image_url": before_yolo_url,
        "after_annotated_image_url": after_yolo_url,
        "yolo_model": yolo_outcome.model_name,
        "yolo_detection_result": yolo_outcome.to_metadata_dict(),
        "ai_model": ai_outcome.model,
        "ai_verification_result": ai_outcome.evaluation,
    }
    if ai_outcome.is_cleaning:
        updates["cleanliness_improvement_score"] = ai_outcome.score
        updates["improvement_score"] = ai_outcome.score
        updates["activity_verification_score"] = None
    else:
        updates["cleanliness_improvement_score"] = None
        updates["improvement_score"] = None
        updates["activity_verification_score"] = ai_outcome.score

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

    awarded_pts = _compute_awarded_points(
        int(activity["points"]),
        ai_outcome.score,
        updates["verification_status"],
    )
    updates["verification_checks"] = _build_verification_checks(
        gps_result=gps_result,
        yolo_outcome=yolo_outcome,
        ai_outcome=ai_outcome,
        activity=activity,
        final_status=updates["verification_status"],
        awarded_points=awarded_pts,
    )

    db.submissions.update_one({"_id": oid, "points_credited": {"$ne": True}}, {"$set": updates})

    if updates["verification_status"] == "Approved" and awarded_pts > 0:
        award_points_for_approved_submission(
            db,
            submission_oid=oid,
            student_oid=student["_id"],
            points=awarded_pts,
        )

    refreshed = db.submissions.find_one({"_id": oid})
    return serialize_submission(db, refreshed)


def delete_college_submission(
    db: Database,
    *,
    college: dict[str, Any],
    submission_id: str,
) -> dict[str, Any]:
    """Allow a college administrator to remove a student's submission and revert any awarded points/media."""
    oid = parse_object_id(submission_id, "submission ID")
    doc = db.submissions.find_one({"_id": oid})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Submission not found.")
    if doc.get("college_id") != college["_id"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You cannot remove submissions belonging to another college.",
        )

    for key in ("before_file_id", "after_file_id", "before_yolo_file_id", "after_yolo_file_id"):
        fid = doc.get(key)
        if fid:
            delete_media_file_from_db(db, str(fid))

    revoked_pts, new_total, new_completed = revoke_points_for_deleted_submission(db, doc)
    db.submissions.delete_one({"_id": oid})

    return {
        "deleted": True,
        "submission_id": submission_id,
        "points_revoked": revoked_pts,
        "student_total_points": new_total,
        "student_completed_activities": new_completed,
    }
