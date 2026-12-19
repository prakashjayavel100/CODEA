from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends
from pymongo import DESCENDING
from pymongo.database import Database

from app.database.mongodb import get_db
from app.schemas.activity import CollegeDashboardResponse, StudentDashboardResponse
from app.services.auth_service import serialize_college, serialize_student
from app.services.badge_service import get_student_badges_overview
from app.services.history_service import serialize_submission
from app.services.leaderboard_service import get_leaderboard
from app.services.streak_service import get_student_streak_summary
from app.utils.security import get_current_college_admin, get_current_student

router = APIRouter(tags=["Dashboard"])

DAILY_MOTIVATIONS = [
    "Every clean campus pathway and native sapling strengthens your local ecosystem for years to come.",
    "Small verified actions—like clearing plastic litter and sorting waste—multiply when a campus acts together.",
    "Healthy soil and litter-free campuses begin with students stepping up in their own neighborhoods.",
    "Sustainability is not a single event; it is a daily habit practiced across classrooms and courtyards.",
    "Each verified cleanup inspires peers to protect shared spaces and reduce single-use waste.",
    "Environmental awareness grows fastest when students turn knowledge into visible, measurable action.",
    "Cleaner grounds, healthier plants, and mindful habits build a greener institution one step at a time.",
]


@router.get("/api/dashboard/me", response_model=StudentDashboardResponse)
def get_my_dashboard(
    current_student: dict[str, Any] = Depends(get_current_student),
    db: Database = Depends(get_db),
) -> StudentDashboardResponse:
    student_data = serialize_student(db, current_student)
    badges_overview = get_student_badges_overview(db, current_student)
    college_oid = current_student.get("college_id")
    leaderboard = get_leaderboard(
        db,
        college_id=college_oid,
        current_student=current_student,
        limit=3,
        include_demo=False,
    )

    recent_docs = list(
        db.submissions.find(
            {
                "student_id": current_student["_id"],
                "verification_status": "Approved",
            }
        )
        .sort("created_at", DESCENDING)
        .limit(3)
    )
    recent_activities = [serialize_submission(db, doc) for doc in recent_docs]
    pending_retry_count = db.submissions.count_documents(
        {"student_id": current_student["_id"], "verification_status": "Pending Retry"}
    )

    next_badge = badges_overview.next_badge
    streak_summary = get_student_streak_summary(db, current_student)
    day_index = datetime.now(timezone.utc).timetuple().tm_yday % len(DAILY_MOTIVATIONS)

    return StudentDashboardResponse(
        student=student_data.model_dump(),
        college=student_data.college_location or {"college_name": student_data.college_name},
        stats={
            "total_points": student_data.total_points,
            "completed_activities": student_data.completed_activities,
            "badges_earned": student_data.badges_earned,
            "current_rank": student_data.rank,
            "pending_retry_submissions": int(pending_retry_count),
            "current_streak": streak_summary["current_streak"],
            "longest_streak": streak_summary["longest_streak"],
            "total_qualifying_days": streak_summary["total_qualifying_days"],
        },
        progress={
            "current_level": badges_overview.current_level,
            "next_level_points": badges_overview.next_level_points,
            "completed_activities": student_data.completed_activities,
            "next_badge": next_badge.model_dump() if next_badge else None,
        },
        recent_activities=recent_activities,
        leaderboard_preview=leaderboard.entries[:3],
        daily_motivation=DAILY_MOTIVATIONS[day_index],
        streak_summary=streak_summary,
    )


@router.get("/api/college/dashboard", response_model=CollegeDashboardResponse)
def get_college_dashboard(
    college: dict[str, Any] = Depends(get_current_college_admin),
    db: Database = Depends(get_db),
) -> CollegeDashboardResponse:
    college_oid = college["_id"]
    college_data = serialize_college(college)

    total_students = db.students.count_documents(
        {"college_id": college_oid, "is_active": {"$ne": False}, "is_demo": {"$ne": True}}
    )
    total_submissions = db.submissions.count_documents({"college_id": college_oid})
    approved_submissions = db.submissions.count_documents(
        {"college_id": college_oid, "verification_status": "Approved"}
    )
    rejected_submissions = db.submissions.count_documents(
        {
            "college_id": college_oid,
            "verification_status": {"$in": ["Rejected", "Failed Verification"]},
        }
    )
    pending_retry = db.submissions.count_documents(
        {"college_id": college_oid, "verification_status": "Pending Retry"}
    )

    points_agg = list(
        db.students.aggregate(
            [
                {"$match": {"college_id": college_oid, "is_active": {"$ne": False}, "is_demo": {"$ne": True}}},
                {"$group": {"_id": None, "total": {"$sum": "$total_points"}}},
            ]
        )
    )
    total_points = int(points_agg[0]["total"]) if points_agg else 0

    top_board = get_leaderboard(db, college_id=college_oid, limit=10, include_demo=False)
    recent_docs = list(
        db.submissions.find({"college_id": college_oid}).sort("created_at", DESCENDING).limit(6)
    )

    return CollegeDashboardResponse(
        college=college_data.model_dump(),
        stats={
            "total_students": int(total_students),
            "total_submissions": int(total_submissions),
            "approved_submissions": int(approved_submissions),
            "rejected_submissions": int(rejected_submissions),
            "pending_retry_submissions": int(pending_retry),
            "total_points_earned": total_points,
        },
        top_students=top_board.entries,
        recent_submissions=[serialize_submission(db, doc) for doc in recent_docs],
    )
