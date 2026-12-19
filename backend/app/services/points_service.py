from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from bson import ObjectId
from pymongo import ReturnDocument
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.services.badge_service import sync_student_badges
from app.services.streak_service import evaluate_student_streaks


def award_points_for_approved_submission(
    db: Database,
    *,
    submission_oid: ObjectId,
    student_oid: ObjectId,
    points: int,
) -> Optional[str]:
    """Atomically credit points exactly once for an approved submission via points_transactions."""
    now = datetime.now(timezone.utc)

    # 1. Atomically mark the submission as credited only if not already credited
    claimed = db.submissions.find_one_and_update(
        {
            "_id": submission_oid,
            "verification_status": "Approved",
            "points_credited": {"$ne": True},
        },
        {
            "$set": {
                "points_credited": True,
                "points_awarded": int(points),
                "verified_at": now,
            }
        },
        return_document=ReturnDocument.AFTER,
    )

    if claimed is None:
        existing = db.submissions.find_one({"_id": submission_oid})
        return existing.get("points_transaction_id") if existing else None

    # 2. Insert immutable points_transactions document (unique index on submission_id)
    tx_doc = {
        "student_id": student_oid,
        "submission_id": submission_oid,
        "points": int(points),
        "transaction_type": "activity_reward",
        "created_at": now,
    }
    try:
        tx_res = db.points_transactions.insert_one(tx_doc)
        tx_id_str = str(tx_res.inserted_id)
    except DuplicateKeyError:
        existing_tx = db.points_transactions.find_one({"submission_id": submission_oid})
        return str(existing_tx["_id"]) if existing_tx else None

    db.submissions.update_one(
        {"_id": submission_oid},
        {"$set": {"points_transaction_id": tx_id_str}},
    )

    # 3. Increment student's live point & completion totals
    db.students.update_one(
        {"_id": student_oid},
        {
            "$inc": {
                "total_points": int(points),
                "completed_activities": 1,
            },
            "$set": {"updated_at": now},
        },
    )

    # 4. Recompute daily completions & streaks (Asia/Kolkata), then award any unlocked badges
    evaluate_student_streaks(db, student_oid)
    sync_student_badges(db, student_oid)
    return tx_id_str


def revoke_points_for_deleted_submission(
    db: Database,
    submission_doc: dict[str, Any],
) -> tuple[int, int, int]:
    """Revoke awarded points, completion count, and unearned badges when an admin deletes a submission."""
    submission_oid = submission_doc["_id"]
    student_oid = submission_doc["student_id"]
    now = datetime.now(timezone.utc)

    deleted_tx = db.points_transactions.find_one_and_delete({"submission_id": submission_oid})
    was_approved = (
        deleted_tx is not None
        or bool(submission_doc.get("points_credited"))
        or submission_doc.get("verification_status") == "Approved"
    )
    revoked_points = int(
        deleted_tx.get("points", submission_doc.get("points_awarded", 0))
        if deleted_tx is not None
        else submission_doc.get("points_awarded", 0)
    )

    student = db.students.find_one({"_id": student_oid})
    if not student:
        return revoked_points if was_approved else 0, 0, 0

    current_points = int(student.get("total_points", 0))
    current_completed = int(student.get("completed_activities", 0))

    if was_approved:
        new_points = max(0, current_points - max(0, revoked_points))
        new_completed = max(0, current_completed - 1)
        db.students.update_one(
            {"_id": student_oid},
            {
                "$set": {
                    "total_points": new_points,
                    "completed_activities": new_completed,
                    "updated_at": now,
                }
            },
        )
        evaluate_student_streaks(db, student_oid)
        sync_student_badges(db, student_oid, revoke_unearned=True)
        return revoked_points, new_points, new_completed

    return 0, current_points, current_completed


def award_points_for_quiz_attempt(
    db: Database,
    *,
    attempt_oid: ObjectId,
    student_oid: ObjectId,
    points: int,
    day_number: int,
) -> Optional[str]:
    """Atomically credit quiz points exactly once for a submitted quiz attempt."""
    now = datetime.now(timezone.utc)
    safe_points = max(0, int(points))

    # 1. Atomically mark the quiz attempt as credited only once
    claimed = db.quiz_attempts.find_one_and_update(
        {
            "_id": attempt_oid,
            "completion_status": "completed",
            "points_credited": {"$ne": True},
        },
        {
            "$set": {
                "points_credited": True,
                "earned_points": safe_points,
                "points_credited_at": now,
            }
        },
        return_document=ReturnDocument.AFTER,
    )

    if claimed is None:
        existing = db.quiz_attempts.find_one({"_id": attempt_oid})
        return existing.get("points_transaction_id") if existing else None

    # 2. Insert immutable points_transactions document (distinct transaction_type = quiz_reward)
    tx_doc = {
        "student_id": student_oid,
        "quiz_attempt_id": attempt_oid,
        "day_number": int(day_number),
        "points": safe_points,
        "transaction_type": "quiz_reward",
        "created_at": now,
    }
    try:
        tx_res = db.points_transactions.insert_one(tx_doc)
        tx_id_str = str(tx_res.inserted_id)
    except DuplicateKeyError:
        existing_tx = db.points_transactions.find_one({"quiz_attempt_id": attempt_oid})
        return str(existing_tx["_id"]) if existing_tx else None

    db.quiz_attempts.update_one(
        {"_id": attempt_oid},
        {"$set": {"points_transaction_id": tx_id_str}},
    )

    # 3. Increment student's live total_points + quiz-specific totals (never completed_activities)
    db.students.update_one(
        {"_id": student_oid},
        {
            "$inc": {
                "total_points": safe_points,
                "quiz_points": safe_points,
                "completed_quizzes": 1,
            },
            "$set": {"updated_at": now},
        },
    )

    # 4. Recompute daily completions & streaks (Asia/Kolkata), then award unlocked badges
    evaluate_student_streaks(db, student_oid)
    sync_student_badges(db, student_oid)
    return tx_id_str
