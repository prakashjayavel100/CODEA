from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from bson import ObjectId
from pymongo import ReturnDocument
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.services.badge_service import sync_student_badges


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

    # 4. Evaluate and award any unlocked badges
    sync_student_badges(db, student_oid)
    return tx_id_str
