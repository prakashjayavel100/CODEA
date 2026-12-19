from __future__ import annotations

from typing import Any, List, Optional

from bson import ObjectId
from pymongo import ASCENDING, DESCENDING
from pymongo.database import Database

from app.schemas.activity import LeaderboardEntryResponse, LeaderboardResponse


def compute_student_rank(db: Database, student: dict[str, Any], college_only: bool = True) -> int:
    """Compute a student's live rank within their college (or globally) from database records."""
    total_points = int(student.get("total_points", 0))
    completed = int(student.get("completed_activities", 0))
    created_at = student.get("created_at")

    base_filter: dict[str, Any] = {"is_active": {"$ne": False}, "is_demo": {"$ne": True}}
    if college_only and student.get("college_id"):
        base_filter["college_id"] = student["college_id"]

    higher_count = db.students.count_documents(
        {
            **base_filter,
            "$or": [
                {"total_points": {"$gt": total_points}},
                {"total_points": total_points, "completed_activities": {"$gt": completed}},
                {
                    "total_points": total_points,
                    "completed_activities": completed,
                    "created_at": {"$lt": created_at},
                },
            ],
        }
    )
    return int(higher_count) + 1


def get_leaderboard(
    db: Database,
    *,
    college_id: Optional[ObjectId] = None,
    current_student: Optional[dict[str, Any]] = None,
    limit: int = 50,
    include_demo: bool = False,
) -> LeaderboardResponse:
    """Return live leaderboard sorted by approved total_points DESC."""
    query: dict[str, Any] = {"is_active": {"$ne": False}}
    if college_id is not None:
        query["college_id"] = college_id

    if not include_demo:
        query["is_demo"] = {"$ne": True}
    demo_exists = include_demo and (db.students.count_documents({**query, "is_demo": True}, limit=1) > 0)

    total_students = db.students.count_documents(query)

    docs = list(
        db.students.find(query)
        .sort([("total_points", DESCENDING), ("completed_activities", DESCENDING), ("created_at", ASCENDING)])
        .limit(limit)
    )

    college_cache: dict[ObjectId, str] = {}
    entries: List[LeaderboardEntryResponse] = []
    current_rank: Optional[int] = None
    current_oid = current_student["_id"] if current_student else None

    for idx, doc in enumerate(docs, start=1):
        is_current = current_oid is not None and doc["_id"] == current_oid
        if is_current:
            current_rank = idx

        cid = doc.get("college_id")
        college_name = doc.get("institution_name", "")
        if cid and cid not in college_cache:
            c_doc = db.colleges.find_one({"_id": cid}, {"college_name": 1})
            college_cache[cid] = c_doc["college_name"] if c_doc else college_name
        if cid:
            college_name = college_cache[cid]

        entries.append(
            LeaderboardEntryResponse(
                rank=idx,
                student_record_id=str(doc["_id"]),
                full_name=doc["full_name"],
                avatar_url=doc.get("avatar_url", ""),
                college_id=str(cid) if cid else "",
                college_name=college_name,
                department_or_class=doc.get("department_or_class", ""),
                total_points=int(doc.get("total_points", 0)),
                completed_activities=int(doc.get("completed_activities", 0)),
                is_demo=bool(doc.get("is_demo", False)),
                is_current_student=is_current,
            )
        )

    if current_student and current_rank is None and (include_demo or not current_student.get("is_demo", False)):
        current_rank = compute_student_rank(db, current_student, college_only=(college_id is not None))

    return LeaderboardResponse(
        entries=entries,
        total_students=int(total_students),
        current_student_rank=current_rank,
        includes_demo_accounts=demo_exists,
        scope="college" if college_id is not None else "global",
    )
