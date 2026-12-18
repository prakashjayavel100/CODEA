from __future__ import annotations

from typing import Any, List, Optional

from bson import ObjectId
from fastapi import HTTPException, status
from pymongo import DESCENDING
from pymongo.database import Database

from app.schemas.activity import SubmissionResponse
from app.utils.security import parse_object_id


def serialize_submission(db: Database, doc: dict[str, Any]) -> SubmissionResponse:
    activity = db.activities.find_one({"_id": doc["activity_id"]}) or {}
    student = db.students.find_one({"_id": doc["student_id"]}, {"full_name": 1, "student_id": 1, "college_id": 1}) or {}
    college_oid = doc.get("college_id") or student.get("college_id")
    college = db.colleges.find_one({"_id": college_oid}, {"college_name": 1}) if college_oid else {}

    v_status = doc.get("verification_status", "Pending Retry")
    if v_status == "Pending Manual Review":
        v_status = "Pending Retry"

    gps_status = doc.get("gps_verification_status") or (
        "Legacy" if "before_image_url" not in doc else "Passed"
    )
    can_retry_ai = (
        v_status == "Pending Retry"
        and gps_status in {"Passed", "Pending Retry"}
        and not doc.get("points_credited", False)
    )

    fallback_img = doc.get("image_url") or activity.get("image_url", "/images/activities/campus-cleanliness.png")
    created_at = doc["created_at"]

    ai_result = doc.get("ai_verification_result")
    if ai_result is None and doc.get("verification_result"):
        ai_result = doc.get("verification_result")

    return SubmissionResponse(
        id=str(doc["_id"]),
        student_id=str(doc["student_id"]),
        student_name=student.get("full_name", doc.get("student_name_snapshot", "")),
        student_register_id=student.get("student_id", ""),
        college_id=str(college_oid) if college_oid else "",
        college_name=(college or {}).get("college_name", ""),
        activity_id=str(doc["activity_id"]),
        activity_name=activity.get("activity_name", doc.get("activity_name_snapshot", "Eco Activity")),
        activity_type=activity.get("activity_type", "cleaning"),
        activity_image_url=activity.get("image_url", "/images/activities/campus-cleanliness.png"),
        activity_points=int(activity.get("points", 0)),
        description=doc.get("description", ""),
        before_image_url=doc.get("before_image_url") or fallback_img,
        after_image_url=doc.get("after_image_url") or fallback_img,
        before_latitude=float(doc.get("before_latitude") or 0.0),
        before_longitude=float(doc.get("before_longitude") or 0.0),
        before_accuracy=doc.get("before_accuracy"),
        before_timestamp=doc.get("before_timestamp") or created_at,
        after_latitude=float(doc.get("after_latitude") or 0.0),
        after_longitude=float(doc.get("after_longitude") or 0.0),
        after_accuracy=doc.get("after_accuracy"),
        after_timestamp=doc.get("after_timestamp") or created_at,
        college_distance_before=doc.get("college_distance_before"),
        college_distance_after=doc.get("college_distance_after"),
        distance_between_captures=doc.get("distance_between_captures"),
        college_snapshot=doc.get("college_snapshot"),
        gps_verification_status=gps_status,
        gps_verification_reason=doc.get("gps_verification_reason"),
        ai_model=doc.get("ai_model"),
        ai_verification_result=ai_result,
        cleanliness_improvement_score=doc.get("cleanliness_improvement_score"),
        verification_status=v_status,
        rejection_reason=doc.get("rejection_reason"),
        points_awarded=int(doc.get("points_awarded", 0)),
        points_transaction_id=doc.get("points_transaction_id"),
        can_retry_ai=can_retry_ai,
        created_at=created_at,
        verified_at=doc.get("verified_at") or doc.get("reviewed_at"),
    )


def list_student_submissions(
    db: Database,
    student: dict[str, Any],
    status_filter: Optional[str] = None,
    skip: int = 0,
    limit: int = 50,
) -> List[SubmissionResponse]:
    query: dict[str, Any] = {"student_id": student["_id"]}
    if status_filter and status_filter != "All":
        if status_filter == "Pending Retry":
            query["verification_status"] = {"$in": ["Pending Retry", "Pending Manual Review"]}
        else:
            query["verification_status"] = status_filter

    docs = list(
        db.submissions.find(query)
        .sort("created_at", DESCENDING)
        .skip(max(0, skip))
        .limit(min(100, max(1, limit)))
    )
    return [serialize_submission(db, doc) for doc in docs]


def get_student_submission(
    db: Database,
    student: dict[str, Any],
    submission_id: str,
) -> SubmissionResponse:
    oid = parse_object_id(submission_id, "submission ID")
    doc = db.submissions.find_one({"_id": oid})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Submission not found.")
    if doc["student_id"] != student["_id"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to view this submission.",
        )
    return serialize_submission(db, doc)


def list_college_submissions(
    db: Database,
    college: dict[str, Any],
    status_filter: Optional[str] = None,
    student_record_id: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
) -> List[SubmissionResponse]:
    query: dict[str, Any] = {"college_id": college["_id"]}
    if status_filter and status_filter != "All":
        if status_filter == "Pending Retry":
            query["verification_status"] = {"$in": ["Pending Retry", "Pending Manual Review"]}
        else:
            query["verification_status"] = status_filter
    if student_record_id:
        query["student_id"] = parse_object_id(student_record_id, "student ID")

    docs = list(
        db.submissions.find(query)
        .sort("created_at", DESCENDING)
        .skip(max(0, skip))
        .limit(min(200, max(1, limit)))
    )
    return [serialize_submission(db, doc) for doc in docs]


def get_college_submission(
    db: Database,
    college: dict[str, Any],
    submission_id: str,
) -> SubmissionResponse:
    oid = parse_object_id(submission_id, "submission ID")
    doc = db.submissions.find_one({"_id": oid})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Submission not found.")
    if doc.get("college_id") != college["_id"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You cannot access submissions from another college.",
        )
    return serialize_submission(db, doc)
