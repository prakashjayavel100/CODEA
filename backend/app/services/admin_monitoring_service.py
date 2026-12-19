from __future__ import annotations

from datetime import datetime, time, timezone
from typing import Any, Optional

from bson import ObjectId
from fastapi import HTTPException, status
from pymongo import ASCENDING, DESCENDING
from pymongo.database import Database

from app.services.auth_service import serialize_student
from app.services.badge_service import get_student_badges_overview
from app.services.college_service import get_student_for_college
from app.services.history_service import serialize_submission
from app.services.streak_service import (
    get_college_streak_config,
    get_student_streak_calendar,
    get_student_streak_summary,
)


def _parse_date_bounds(
    date_from: Optional[str],
    date_to: Optional[str],
) -> tuple[Optional[datetime], Optional[datetime]]:
    start_dt = None
    end_dt = None
    if date_from:
        try:
            d = datetime.strptime(date_from.strip(), "%Y-%m-%d").date()
            start_dt = datetime.combine(d, time.min, tzinfo=timezone.utc)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="date_from must be YYYY-MM-DD format.",
            )
    if date_to:
        try:
            d = datetime.strptime(date_to.strip(), "%Y-%m-%d").date()
            end_dt = datetime.combine(d, time.max, tzinfo=timezone.utc)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="date_to must be YYYY-MM-DD format.",
            )
    return start_dt, end_dt


def _build_student_summary_row(db: Database, student: dict[str, Any]) -> dict[str, Any]:
    s_oid = student["_id"]
    base = serialize_student(db, student).model_dump()

    total_subs = int(db.submissions.count_documents({"student_id": s_oid}))
    approved_subs = int(db.submissions.count_documents({"student_id": s_oid, "verification_status": "Approved"}))
    rejected_subs = int(
        db.submissions.count_documents(
            {"student_id": s_oid, "verification_status": {"$in": ["Rejected", "Failed Verification"]}}
        )
    )
    completed_quizzes = int(db.quiz_attempts.count_documents({"student_id": s_oid, "completion_status": "completed"}))

    quiz_pts = 0
    eco_pts = 0
    for tx in db.points_transactions.find({"student_id": s_oid}, {"transaction_type": 1, "points": 1}):
        pts = int(tx.get("points", 0))
        if tx.get("transaction_type") == "quiz_reward":
            quiz_pts += pts
        elif tx.get("transaction_type") == "activity_reward":
            eco_pts += pts

    # Include legacy demo points cleanly if no granular transaction rows exist
    total_pts = int(student.get("total_points", 0))
    if eco_pts == 0 and quiz_pts == 0 and total_pts > 0:
        eco_pts = max(0, total_pts - int(student.get("quiz_points", 0)))
        quiz_pts = int(student.get("quiz_points", 0))

    badge_rows = list(db.student_badges.find({"student_id": s_oid}, {"badge_id": 1, "badge_name": 1}))
    badge_ids = [r["badge_id"] for r in badge_rows]
    badge_slugs = [
        b["slug"]
        for b in db.badges.find({"_id": {"$in": badge_ids}}, {"slug": 1})
    ] if badge_ids else []

    return {
        **base,
        "eco_points": eco_pts,
        "quiz_points": quiz_pts,
        "total_submissions": total_subs,
        "approved_submissions": approved_subs,
        "rejected_submissions": rejected_subs,
        "completed_quizzes": completed_quizzes,
        "badge_slugs": badge_slugs,
        "current_streak": int(student.get("current_streak", 0)),
        "longest_streak": int(student.get("longest_streak", 0)),
        "total_qualifying_days": int(student.get("total_qualifying_days", 0)),
        "last_qualifying_date": student.get("last_qualifying_date"),
    }


def list_monitored_students(
    db: Database,
    college: dict[str, Any],
    *,
    search: Optional[str] = None,
    department: Optional[str] = None,
    activity_slug: Optional[str] = None,
    submission_status: Optional[str] = None,
    quiz_status: Optional[str] = None,
    streak_filter: Optional[str] = None,
    badge_slug: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
) -> dict[str, Any]:
    start_dt, end_dt = _parse_date_bounds(date_from, date_to)
    college_oid = college["_id"]

    query: dict[str, Any] = {"college_id": college_oid}
    if department and department != "All":
        query["department_or_class"] = department
    if search and search.strip():
        q = search.strip()
        query["$or"] = [
            {"full_name": {"$regex": q, "$options": "i"}},
            {"student_id": {"$regex": q, "$options": "i"}},
            {"email": {"$regex": q, "$options": "i"}},
        ]

    # Filter by submission activity / status / date range
    if (activity_slug and activity_slug != "All") or (submission_status and submission_status != "All") or start_dt or end_dt:
        sub_query: dict[str, Any] = {"college_id": college_oid}
        if activity_slug and activity_slug != "All":
            act = db.activities.find_one({"slug": activity_slug}, {"_id": 1})
            if not act:
                return {"students": [], "total_count": 0, "streak_config": get_college_streak_config(db, college_oid)}
            sub_query["activity_id"] = act["_id"]
        if submission_status and submission_status != "All":
            sub_query["verification_status"] = submission_status
        if start_dt or end_dt:
            dt_q: dict[str, Any] = {}
            if start_dt:
                dt_q["$gte"] = start_dt
            if end_dt:
                dt_q["$lte"] = end_dt
            sub_query["created_at"] = dt_q

        matching_sids = list({doc["student_id"] for doc in db.submissions.find(sub_query, {"student_id": 1})})
        if (activity_slug and activity_slug != "All") or (submission_status and submission_status != "All"):
            query["_id"] = {"$in": matching_sids}
        elif start_dt or end_dt:
            # In date-range filter, match students who had either eco submissions OR quizzes in that window
            quiz_dt_q: dict[str, Any] = {"completion_status": "completed"}
            dt_q2: dict[str, Any] = {}
            if start_dt:
                dt_q2["$gte"] = start_dt
            if end_dt:
                dt_q2["$lte"] = end_dt
            quiz_dt_q["submitted_at"] = dt_q2
            quiz_sids = {doc["student_id"] for doc in db.quiz_attempts.find(quiz_dt_q, {"student_id": 1})}
            query["_id"] = {"$in": list(set(matching_sids) | quiz_sids)}

    students = list(
        db.students.find(query).sort(
            [("total_points", DESCENDING), ("current_streak", DESCENDING), ("full_name", ASCENDING)]
        )
    )

    rows: list[dict[str, Any]] = []
    for st in students:
        row = _build_student_summary_row(db, st)

        if quiz_status == "completed" and row["completed_quizzes"] == 0:
            continue
        if quiz_status == "none" and row["completed_quizzes"] > 0:
            continue

        if streak_filter == "active" and row["current_streak"] < 1:
            continue
        if streak_filter == "streak_7" and row["longest_streak"] < 7:
            continue
        if streak_filter == "streak_30" and row["longest_streak"] < 30:
            continue
        if streak_filter == "zero" and row["current_streak"] != 0:
            continue

        if badge_slug and badge_slug != "All" and badge_slug not in row["badge_slugs"]:
            continue

        rows.append(row)

    return {
        "students": rows,
        "total_count": len(rows),
        "streak_config": get_college_streak_config(db, college_oid),
    }


def get_student_activities_history(
    db: Database,
    student: dict[str, Any],
    *,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
) -> list[dict[str, Any]]:
    start_dt, end_dt = _parse_date_bounds(date_from, date_to)
    query: dict[str, Any] = {"student_id": student["_id"]}
    if start_dt or end_dt:
        dt_q: dict[str, Any] = {}
        if start_dt:
            dt_q["$gte"] = start_dt
        if end_dt:
            dt_q["$lte"] = end_dt
        query["created_at"] = dt_q

    cat_map = {doc["_id"]: doc.get("category", "general") for doc in db.activities.find({}, {"category": 1})}
    docs = list(db.submissions.find(query).sort("created_at", DESCENDING))
    results: list[dict[str, Any]] = []
    for doc in docs:
        serialized = serialize_submission(db, doc).model_dump()
        serialized["activity_category"] = cat_map.get(doc["activity_id"], serialized.get("activity_type", "general"))
        results.append(serialized)
    return results


def get_student_quiz_monitoring_history(
    db: Database,
    student: dict[str, Any],
    *,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
) -> list[dict[str, Any]]:
    start_dt, end_dt = _parse_date_bounds(date_from, date_to)
    query: dict[str, Any] = {"student_id": student["_id"]}
    if start_dt or end_dt:
        dt_q: dict[str, Any] = {}
        if start_dt:
            dt_q["$gte"] = start_dt
        if end_dt:
            dt_q["$lte"] = end_dt
        query["started_at"] = dt_q

    docs = list(db.quiz_attempts.find(query).sort("started_at", DESCENDING))
    rows: list[dict[str, Any]] = []
    for doc in docs:
        total_q = int(doc.get("total_questions", len(doc.get("question_ids", []))))
        score = int(doc.get("score", 0))
        is_completed = doc.get("completion_status") == "completed"
        incorrect = max(0, total_q - score) if is_completed else 0
        pct = round((score / total_q) * 100.0, 1) if (is_completed and total_q > 0) else 0.0
        rows.append(
            {
                "attempt_id": str(doc["_id"]),
                "day_number": int(doc.get("day_number", 1)),
                "week_number": int(doc.get("week_number", 1)),
                "topic": doc.get("topic", ""),
                "document_version": int(doc.get("document_version", 1)),
                "total_questions": total_q,
                "correct_answers": score,
                "incorrect_answers": incorrect,
                "final_score": score,
                "accuracy_percent": pct,
                "earned_points": int(doc.get("earned_points", 0)),
                "completion_status": doc.get("completion_status", "in_progress"),
                "started_at": doc.get("started_at"),
                "submitted_at": doc.get("submitted_at"),
            }
        )
    return rows


def get_student_points_monitoring_history(
    db: Database,
    student: dict[str, Any],
    *,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
) -> dict[str, Any]:
    start_dt, end_dt = _parse_date_bounds(date_from, date_to)
    s_oid = student["_id"]
    query: dict[str, Any] = {"student_id": s_oid}
    if start_dt or end_dt:
        dt_q: dict[str, Any] = {}
        if start_dt:
            dt_q["$gte"] = start_dt
        if end_dt:
            dt_q["$lte"] = end_dt
        query["created_at"] = dt_q

    tx_docs = list(db.points_transactions.find(query).sort("created_at", DESCENDING))
    sub_cache: dict[ObjectId, str] = {}
    quiz_cache: dict[ObjectId, dict[str, Any]] = {}

    transactions: list[dict[str, Any]] = []
    eco_sum = 0
    quiz_sum = 0
    other_sum = 0

    for tx in tx_docs:
        t_type = tx.get("transaction_type", "other")
        pts = int(tx.get("points", 0))
        reason = tx.get("reason", "")

        if t_type == "activity_reward":
            eco_sum += pts
            sub_id = tx.get("submission_id")
            if isinstance(sub_id, ObjectId):
                if sub_id not in sub_cache:
                    sub = db.submissions.find_one({"_id": sub_id}, {"activity_id": 1})
                    act_name = "Eco-Activity"
                    if sub and sub.get("activity_id"):
                        act = db.activities.find_one({"_id": sub["activity_id"]}, {"activity_name": 1})
                        if act:
                            act_name = act["activity_name"]
                    sub_cache[sub_id] = act_name
                reason = reason or f"Approved Eco-Activity: {sub_cache[sub_id]}"
            else:
                reason = reason or "Approved Eco-Activity"
        elif t_type == "quiz_reward":
            quiz_sum += pts
            att_id = tx.get("quiz_attempt_id")
            if isinstance(att_id, ObjectId):
                if att_id not in quiz_cache:
                    att = db.quiz_attempts.find_one({"_id": att_id}, {"day_number": 1, "topic": 1, "score": 1, "total_questions": 1})
                    quiz_cache[att_id] = att or {}
                q_info = quiz_cache[att_id]
                day_n = q_info.get("day_number") or tx.get("day_number", 1)
                topic = q_info.get("topic", "Daily Quiz")
                reason = reason or f"Daily Quiz Day {day_n}: {topic}"
            else:
                reason = reason or f"Daily Quiz Day {tx.get('day_number', 1)}"
        else:
            other_sum += pts
            reason = reason or t_type.replace("_", " ").title()

        transactions.append(
            {
                "id": str(tx["_id"]),
                "transaction_type": t_type,
                "points": pts,
                "reason": reason,
                "created_at": tx.get("created_at"),
            }
        )

    return {
        "total_points": int(student.get("total_points", 0)),
        "eco_activity_points": eco_sum,
        "quiz_points": quiz_sum,
        "other_points": other_sum,
        "transactions": transactions,
    }


def get_student_streaks_monitoring_history(
    db: Database,
    student: dict[str, Any],
    *,
    month: Optional[str] = None,
) -> dict[str, Any]:
    summary = get_student_streak_summary(db, student)
    calendar_data = get_student_streak_calendar(db, student, month_str=month)
    history = list(
        db.daily_completions.find({"student_id": student["_id"]}, {"_id": 0, "student_id": 0, "college_id": 0})
        .sort("completion_date", DESCENDING)
    )
    missed_days = [
        h["completion_date"]
        for h in history
        if h.get("daily_completion_status") in ("missed", "partial") and not h.get("qualifying_day")
    ]
    return {
        "summary": summary,
        "calendar": calendar_data,
        "daily_completions": history,
        "missed_days": missed_days,
        "streak_reset_dates": summary.get("streak_reset_dates", []),
    }


def get_student_badges_monitoring_history(
    db: Database,
    student: dict[str, Any],
) -> dict[str, Any]:
    overview = get_student_badges_overview(db, student).model_dump()
    extra_map = {
        str(row["badge_id"]): row
        for row in db.student_badges.find({"student_id": student["_id"]})
    }
    for b in overview["earned_badges"]:
        extra = extra_map.get(b["id"], {})
        b["qualifying_streak"] = extra.get("qualifying_streak")
        b["achievement_type"] = extra.get("achievement_type") or b.get("achievement_type")
    return overview


def get_full_student_monitoring_detail(
    db: Database,
    college: dict[str, Any],
    student_id_str: str,
    *,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    month: Optional[str] = None,
) -> dict[str, Any]:
    student = get_student_for_college(db, college, student_id_str)
    return {
        "overview": _build_student_summary_row(db, student),
        "activities": get_student_activities_history(db, student, date_from=date_from, date_to=date_to),
        "quizzes": get_student_quiz_monitoring_history(db, student, date_from=date_from, date_to=date_to),
        "points": get_student_points_monitoring_history(db, student, date_from=date_from, date_to=date_to),
        "streaks": get_student_streaks_monitoring_history(db, student, month=month),
        "badges": get_student_badges_monitoring_history(db, student),
    }
