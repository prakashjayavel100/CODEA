from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, List, Optional, Tuple

from bson import ObjectId
from pymongo import ASCENDING
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.schemas.activity import BadgeResponse, BadgesOverviewResponse


LEVEL_THRESHOLDS: List[Tuple[int, str]] = [
    (1000, "Planet Protector"),
    (500, "Eco Champion"),
    (300, "Canopy Steward"),
    (100, "Sprout Builder"),
    (0, "Seed Starter"),
]


def compute_level(total_points: int) -> Tuple[str, Optional[int]]:
    """Return (current_level_name, next_level_threshold_points)."""
    for idx, (threshold, name) in enumerate(LEVEL_THRESHOLDS):
        if total_points >= threshold:
            next_threshold = LEVEL_THRESHOLDS[idx - 1][0] if idx > 0 else None
            return name, next_threshold
    return "Seed Starter", 100


def _count_approved_tree_activities(db: Database, student_oid: ObjectId) -> int:
    tree_activity_ids = [
        doc["_id"]
        for doc in db.activities.find({"category": "tree"}, {"_id": 1})
    ]
    if not tree_activity_ids:
        return 0
    return int(
        db.submissions.count_documents(
            {
                "student_id": student_oid,
                "activity_id": {"$in": tree_activity_ids},
                "verification_status": "Approved",
            }
        )
    )


def sync_student_badges(
    db: Database,
    student_oid: ObjectId,
    *,
    revoke_unearned: bool = False,
) -> List[str]:
    """Evaluate all badge criteria against verified totals and award (or reconcile) earned badges."""
    student = db.students.find_one({"_id": student_oid})
    if not student:
        return []

    total_points = int(student.get("total_points", 0))
    completed_activities = int(student.get("completed_activities", 0))
    tree_count = _count_approved_tree_activities(db, student_oid)
    current_streak = int(student.get("current_streak", 0))
    longest_streak = int(student.get("longest_streak", 0))
    total_qualifying_days = int(student.get("total_qualifying_days", 0))
    qualifying_months = list(student.get("qualifying_months") or [])

    newly_awarded: List[str] = []
    now = datetime.now(timezone.utc)

    for badge in db.badges.find():
        earned = False
        points_req = badge.get("points_requirement")
        act_req = badge.get("activity_requirement")
        cat_req = badge.get("category_requirement")
        streak_req = badge.get("streak_requirement")
        monthly_req = bool(badge.get("monthly_requirement", False))

        if monthly_req:
            earned = len(qualifying_months) > 0
        elif streak_req is not None:
            req_days = int(streak_req)
            if req_days == 1:
                earned = max(total_qualifying_days, longest_streak, current_streak) >= 1
            else:
                earned = max(longest_streak, current_streak) >= req_days
        elif points_req is not None and total_points >= int(points_req):
            earned = True
        elif act_req is not None:
            if cat_req == "tree":
                earned = tree_count >= int(act_req)
            else:
                earned = completed_activities >= int(act_req)

        if not earned:
            if revoke_unearned:
                db.student_badges.delete_many({"student_id": student_oid, "badge_id": badge["_id"]})
            continue

        try:
            res = db.student_badges.update_one(
                {"student_id": student_oid, "badge_id": badge["_id"]},
                {
                    "$setOnInsert": {
                        "student_id": student_oid,
                        "badge_id": badge["_id"],
                        "badge_name": badge["badge_name"],
                        "achievement_type": badge.get("achievement_type") or badge.get("slug"),
                        "qualifying_streak": longest_streak if (streak_req is not None or monthly_req) else None,
                        "qualifying_months": qualifying_months if monthly_req else None,
                        "awarded_at": now,
                    }
                },
                upsert=True,
            )
            if res.upserted_id is not None:
                newly_awarded.append(badge["badge_name"])
        except DuplicateKeyError:
            pass

    return newly_awarded


def get_student_badges_overview(db: Database, student: dict[str, Any]) -> BadgesOverviewResponse:
    """Return earned/locked badges and progress for the authenticated student."""
    student_oid = student["_id"]
    total_points = int(student.get("total_points", 0))
    completed_activities = int(student.get("completed_activities", 0))
    tree_count = _count_approved_tree_activities(db, student_oid)
    current_streak = int(student.get("current_streak", 0))
    total_qualifying_days = int(student.get("total_qualifying_days", 0))
    qualifying_months = list(student.get("qualifying_months") or [])

    awarded_map = {
        row["badge_id"]: row["awarded_at"]
        for row in db.student_badges.find({"student_id": student_oid})
    }

    earned_badges: List[BadgeResponse] = []
    locked_badges: List[BadgeResponse] = []

    for badge in db.badges.find().sort([("display_order", ASCENDING), ("points_requirement", ASCENDING), ("activity_requirement", ASCENDING)]):
        awarded_at = awarded_map.get(badge["_id"])
        is_earned = awarded_at is not None

        points_req = badge.get("points_requirement")
        act_req = badge.get("activity_requirement")
        cat_req = badge.get("category_requirement")
        streak_req = badge.get("streak_requirement")
        monthly_req = bool(badge.get("monthly_requirement", False))

        if is_earned:
            progress_pct = 100
            progress_label = "Completed"
        elif monthly_req:
            progress_pct = 100 if len(qualifying_months) > 0 else min(95, int((current_streak / 30) * 100))
            progress_label = "Full calendar month" if len(qualifying_months) == 0 else "Completed"
        elif streak_req is not None:
            req_days = max(1, int(streak_req))
            cur_val = total_qualifying_days if req_days == 1 else current_streak
            progress_pct = min(100, int((cur_val / req_days) * 100))
            unit = "day" if req_days == 1 else "consecutive days"
            progress_label = f"{min(cur_val, req_days)} / {req_days} {unit}"
        elif points_req is not None:
            req_val = max(1, int(points_req))
            progress_pct = min(100, int((total_points / req_val) * 100))
            progress_label = f"{min(total_points, req_val)} / {req_val} pts"
        elif act_req is not None:
            req_val = max(1, int(act_req))
            current_val = tree_count if cat_req == "tree" else completed_activities
            progress_pct = min(100, int((current_val / req_val) * 100))
            unit = "tree activities" if cat_req == "tree" else "activities"
            progress_label = f"{min(current_val, req_val)} / {req_val} {unit}"
        else:
            progress_pct = 0
            progress_label = "In progress"

        item = BadgeResponse(
            id=str(badge["_id"]),
            slug=badge["slug"],
            badge_name=badge["badge_name"],
            description=badge["description"],
            points_requirement=points_req,
            activity_requirement=act_req,
            category_requirement=cat_req,
            streak_requirement=streak_req,
            monthly_requirement=monthly_req,
            achievement_type=badge.get("achievement_type"),
            image_url=badge["image_url"],
            earned=is_earned,
            awarded_at=awarded_at,
            progress_percent=progress_pct,
            progress_label=progress_label,
        )
        if is_earned:
            earned_badges.append(item)
        else:
            locked_badges.append(item)

    current_level, next_level_points = compute_level(total_points)
    next_badge = max(locked_badges, key=lambda b: b.progress_percent) if locked_badges else None

    return BadgesOverviewResponse(
        total_points=total_points,
        completed_activities=completed_activities,
        current_level=current_level,
        next_level_points=next_level_points,
        earned_badges=earned_badges,
        locked_badges=locked_badges,
        next_badge=next_badge,
    )
