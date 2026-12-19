from __future__ import annotations

import calendar
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from typing import Any, Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from bson import ObjectId
from pymongo import ASCENDING, DESCENDING
from pymongo.database import Database

from app.config import get_settings

IST_TZ = timezone(timedelta(hours=5, minutes=30), name="Asia/Kolkata")


def get_streak_tz():
    tz_name = (get_settings().STREAK_TIMEZONE or "Asia/Kolkata").strip()
    try:
        return ZoneInfo(tz_name)
    except ZoneInfoNotFoundError:
        if tz_name == "Asia/Kolkata":
            return IST_TZ
        return timezone.utc
    except Exception:
        return IST_TZ


def to_local_date(dt: Optional[datetime], tz: Optional[ZoneInfo] = None) -> Optional[date]:
    if not isinstance(dt, datetime):
        return None
    target_tz = tz or get_streak_tz()
    aware = dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)
    return aware.astimezone(target_tz).date()


def get_college_streak_config(db: Database, college_oid: Optional[ObjectId] = None) -> dict[str, Any]:
    """Return configured daily task requirements for streaks (college override -> global -> env default)."""
    settings = get_settings()
    default_eco = max(0, int(settings.DAILY_REQUIRED_ECO_ACTIVITIES))
    default_quiz = max(0, int(settings.DAILY_REQUIRED_QUIZZES))

    rule_doc = None
    if college_oid is not None:
        rule_doc = db.daily_streak_rules.find_one({"scope_key": f"college:{str(college_oid)}"})
    if rule_doc is None:
        rule_doc = db.daily_streak_rules.find_one({"scope_key": "global"})

    req_eco = int(rule_doc["required_eco_activities"]) if rule_doc and "required_eco_activities" in rule_doc else default_eco
    req_quiz = int(rule_doc["required_quizzes"]) if rule_doc and "required_quizzes" in rule_doc else default_quiz
    return {
        "required_eco_activities": max(0, req_eco),
        "required_quizzes": max(0, req_quiz),
        "timezone": settings.STREAK_TIMEZONE or "Asia/Kolkata",
        "updated_at": rule_doc.get("updated_at") if rule_doc else None,
    }


def update_college_streak_config(
    db: Database,
    college_oid: ObjectId,
    *,
    required_eco_activities: int,
    required_quizzes: int,
    date_override: Optional[str] = None,
) -> dict[str, Any]:
    """Update configurable daily task requirements for a college (or a specific YYYY-MM-DD date)."""
    now = datetime.now(timezone.utc)
    clean_eco = max(0, int(required_eco_activities))
    clean_quiz = max(0, int(required_quizzes))
    scope_key = (
        f"college:{str(college_oid)}:date:{date_override}"
        if date_override
        else f"college:{str(college_oid)}"
    )
    db.daily_streak_rules.update_one(
        {"scope_key": scope_key},
        {
            "$set": {
                "scope_key": scope_key,
                "college_id": college_oid,
                "date_override": date_override,
                "required_eco_activities": clean_eco,
                "required_quizzes": clean_quiz,
                "updated_at": now,
            },
            "$setOnInsert": {"created_at": now},
        },
        upsert=True,
    )
    return get_college_streak_config(db, college_oid)


def _load_date_overrides(db: Database, college_oid: Optional[ObjectId]) -> dict[str, tuple[int, int]]:
    prefixes = []
    if college_oid is not None:
        prefixes.append(f"college:{str(college_oid)}:date:")
    prefixes.append("date:")

    overrides: dict[str, tuple[int, int]] = {}
    for doc in db.daily_streak_rules.find({"date_override": {"$type": "string"}}):
        sk = doc.get("scope_key", "")
        d_str = doc.get("date_override")
        if not d_str:
            continue
        if college_oid is not None and sk == f"college:{str(college_oid)}:date:{d_str}":
            overrides[d_str] = (max(0, int(doc.get("required_eco_activities", 1))), max(0, int(doc.get("required_quizzes", 1))))
        elif sk == f"date:{d_str}" and d_str not in overrides:
            overrides[d_str] = (max(0, int(doc.get("required_eco_activities", 1))), max(0, int(doc.get("required_quizzes", 1))))
    return overrides


def _build_required_task_list(req_eco: int, req_quiz: int) -> list[dict[str, Any]]:
    tasks: list[dict[str, Any]] = []
    if req_eco > 0:
        tasks.append(
            {
                "key": "approved_eco_activity",
                "label": f"{req_eco} Approved Eco-Activity" if req_eco == 1 else f"{req_eco} Approved Eco-Activities",
                "required_count": req_eco,
            }
        )
    if req_quiz > 0:
        tasks.append(
            {
                "key": "completed_quiz",
                "label": f"{req_quiz} Completed Daily Quiz" if req_quiz == 1 else f"{req_quiz} Completed Daily Quizzes",
                "required_count": req_quiz,
            }
        )
    return tasks


def evaluate_student_streaks(
    db: Database,
    student_oid: ObjectId,
    *,
    reference_now_utc: Optional[datetime] = None,
) -> dict[str, Any]:
    """Deterministically recompute daily_completions, current/longest streaks, and qualifying calendar months."""
    student = db.students.find_one({"_id": student_oid})
    if not student:
        return {}

    tz = get_streak_tz()
    now_utc = reference_now_utc or datetime.now(timezone.utc)
    if now_utc.tzinfo is None:
        now_utc = now_utc.replace(tzinfo=timezone.utc)
    today_local = now_utc.astimezone(tz).date()
    today_str = today_local.isoformat()

    college_oid = student.get("college_id")
    base_cfg = get_college_streak_config(db, college_oid)
    default_eco = base_cfg["required_eco_activities"]
    default_quiz = base_cfg["required_quizzes"]
    date_overrides = _load_date_overrides(db, college_oid)

    eco_approved_by_day: dict[date, int] = defaultdict(int)
    eco_pending_by_day: dict[date, int] = defaultdict(int)
    quiz_completed_by_day: dict[date, int] = defaultdict(int)

    for sub in db.submissions.find(
        {"student_id": student_oid},
        {"verification_status": 1, "created_at": 1},
    ):
        d = to_local_date(sub.get("created_at"), tz)
        if d is None:
            continue
        if sub.get("verification_status") == "Approved":
            eco_approved_by_day[d] += 1
        elif sub.get("verification_status") in ("Pending Retry", "Pending Manual Review"):
            eco_pending_by_day[d] += 1

    for qa in db.quiz_attempts.find(
        {"student_id": student_oid, "completion_status": "completed"},
        {"submitted_at": 1, "started_at": 1},
    ):
        d = to_local_date(qa.get("submitted_at") or qa.get("started_at"), tz)
        if d is not None:
            quiz_completed_by_day[d] += 1

    all_active_dates = sorted(
        set(eco_approved_by_day.keys())
        | set(eco_pending_by_day.keys())
        | set(quiz_completed_by_day.keys())
    )
    # Ignore any future dates beyond today_local if testing with controlled reference_now_utc
    all_active_dates = [d for d in all_active_dates if d <= today_local]

    running_streak = 0
    longest_streak = 0
    total_qualifying_days = 0
    last_qualifying_date: Optional[str] = None
    streak_reset_dates: list[str] = []
    missed_days: list[str] = []
    evaluated_by_date: dict[date, dict[str, Any]] = {}

    if all_active_dates:
        start_date = all_active_dates[0]
        cur = start_date
        while cur <= today_local:
            d_str = cur.isoformat()
            req_eco, req_quiz = date_overrides.get(d_str, (default_eco, default_quiz))
            req_tasks = _build_required_task_list(req_eco, req_quiz)

            eco_cnt = eco_approved_by_day.get(cur, 0)
            quiz_cnt = quiz_completed_by_day.get(cur, 0)
            pending_cnt = eco_pending_by_day.get(cur, 0)

            completed_tasks: list[str] = []
            incomplete_tasks: list[str] = []

            if req_eco > 0:
                if eco_cnt >= req_eco:
                    completed_tasks.append("approved_eco_activity")
                else:
                    incomplete_tasks.append("approved_eco_activity")
            if req_quiz > 0:
                if quiz_cnt >= req_quiz:
                    completed_tasks.append("completed_quiz")
                else:
                    incomplete_tasks.append("completed_quiz")

            has_requirement = (req_eco > 0 or req_quiz > 0)
            qualifying = has_requirement and len(incomplete_tasks) == 0

            if not has_requirement:
                day_status = "none"
                day_streak_val = running_streak
            elif qualifying:
                day_status = "completed"
                running_streak += 1
                longest_streak = max(longest_streak, running_streak)
                total_qualifying_days += 1
                last_qualifying_date = d_str
                day_streak_val = running_streak
            elif cur == today_local:
                # Today is still active: partial if any task done or pending, else open/pending
                if completed_tasks or pending_cnt > 0:
                    day_status = "partial"
                else:
                    day_status = "pending"
                # Keep prior days' running_streak intact until midnight Asia/Kolkata passes
                day_streak_val = running_streak
            else:
                day_status = "partial" if (completed_tasks or pending_cnt > 0) else "missed"
                missed_days.append(d_str)
                if running_streak > 0:
                    streak_reset_dates.append(d_str)
                running_streak = 0
                day_streak_val = 0

            evaluated_by_date[cur] = {
                "student_id": student_oid,
                "college_id": college_oid,
                "completion_date": d_str,
                "required_tasks": req_tasks,
                "completed_tasks": completed_tasks,
                "incomplete_tasks": incomplete_tasks,
                "eco_approved_count": int(eco_cnt),
                "quiz_completed_count": int(quiz_cnt),
                "daily_completion_status": day_status,
                "qualifying_day": bool(qualifying),
                "streak_value": int(day_streak_val),
                "updated_at": now_utc,
            }
            cur += timedelta(days=1)

    # Check calendar-month completion for MONTHLY CHAMPION (never awarded for partial/scattered months)
    seen_months = sorted({(d.year, d.month) for d in evaluated_by_date.keys()})
    qualifying_months: list[str] = []
    for y, m in seen_months:
        days_in_month = calendar.monthrange(y, m)[1]
        required_days_in_month = 0
        all_required_done = True
        for day_num in range(1, days_in_month + 1):
            d_obj = date(y, m, day_num)
            d_str = d_obj.isoformat()
            req_eco, req_quiz = date_overrides.get(d_str, (default_eco, default_quiz))
            if req_eco > 0 or req_quiz > 0:
                required_days_in_month += 1
                entry = evaluated_by_date.get(d_obj)
                if not entry or not entry.get("qualifying_day"):
                    all_required_done = False
                    break
        if required_days_in_month > 0 and all_required_done:
            qualifying_months.append(f"{y:04d}-{m:02d}")

    # Persist daily_completions cleanly and prune stale rows if submissions were deleted
    if evaluated_by_date:
        valid_date_strs = [entry["completion_date"] for entry in evaluated_by_date.values()]
        db.daily_completions.delete_many(
            {
                "student_id": student_oid,
                "completion_date": {"$nin": valid_date_strs},
            }
        )
        for entry in evaluated_by_date.values():
            db.daily_completions.update_one(
                {
                    "student_id": student_oid,
                    "completion_date": entry["completion_date"],
                },
                {
                    "$set": entry,
                    "$setOnInsert": {"created_at": now_utc},
                },
                upsert=True,
            )
    else:
        db.daily_completions.delete_many({"student_id": student_oid})

    db.students.update_one(
        {"_id": student_oid},
        {
            "$set": {
                "current_streak": int(running_streak),
                "longest_streak": int(longest_streak),
                "last_qualifying_date": last_qualifying_date,
                "total_qualifying_days": int(total_qualifying_days),
                "qualifying_months": qualifying_months,
                "streak_reset_dates": streak_reset_dates,
                "streak_updated_at": now_utc,
            }
        },
    )

    today_entry = evaluated_by_date.get(today_local)
    return {
        "today_date": today_str,
        "current_streak": int(running_streak),
        "longest_streak": int(longest_streak),
        "total_qualifying_days": int(total_qualifying_days),
        "last_qualifying_date": last_qualifying_date,
        "qualifying_months": qualifying_months,
        "streak_reset_dates": streak_reset_dates,
        "missed_days": missed_days,
        "today_entry": today_entry,
    }


def get_student_streak_summary(
    db: Database,
    student: dict[str, Any],
    *,
    reference_now_utc: Optional[datetime] = None,
) -> dict[str, Any]:
    """Read-only streak summary, today's task progress, next milestone, and 4 uploaded badge statuses."""
    student_oid = student["_id"]
    tz = get_streak_tz()
    now_utc = reference_now_utc or datetime.now(timezone.utc)
    if now_utc.tzinfo is None:
        now_utc = now_utc.replace(tzinfo=timezone.utc)
    today_local = now_utc.astimezone(tz).date()
    today_str = today_local.isoformat()

    college_oid = student.get("college_id")
    cfg = get_college_streak_config(db, college_oid)
    overrides = _load_date_overrides(db, college_oid)
    req_eco, req_quiz = overrides.get(today_str, (cfg["required_eco_activities"], cfg["required_quizzes"]))

    # Compute today's live task counts directly so no stale state appears
    eco_today = 0
    eco_pending_today = 0
    for sub in db.submissions.find({"student_id": student_oid}, {"verification_status": 1, "created_at": 1}):
        if to_local_date(sub.get("created_at"), tz) == today_local:
            if sub.get("verification_status") == "Approved":
                eco_today += 1
            elif sub.get("verification_status") in ("Pending Retry", "Pending Manual Review"):
                eco_pending_today += 1

    quiz_today = 0
    for qa in db.quiz_attempts.find({"student_id": student_oid, "completion_status": "completed"}, {"submitted_at": 1, "started_at": 1}):
        if to_local_date(qa.get("submitted_at") or qa.get("started_at"), tz) == today_local:
            quiz_today += 1

    current_streak = int(student.get("current_streak", 0))
    longest_streak = int(student.get("longest_streak", 0))
    total_qualifying_days = int(student.get("total_qualifying_days", 0))
    last_qualifying_date = student.get("last_qualifying_date")
    qualifying_months = list(student.get("qualifying_months") or [])
    streak_reset_dates = list(student.get("streak_reset_dates") or [])

    eco_done = (req_eco == 0) or (eco_today >= req_eco)
    quiz_done = (req_quiz == 0) or (quiz_today >= req_quiz)
    has_req = (req_eco > 0 or req_quiz > 0)
    if not has_req:
        today_status = "none"
    elif eco_done and quiz_done:
        today_status = "completed"
    elif eco_today > 0 or quiz_today > 0 or eco_pending_today > 0:
        today_status = "partial"
    else:
        today_status = "pending"

    today_tasks = []
    if req_eco > 0:
        today_tasks.append(
            {
                "key": "approved_eco_activity",
                "label": "Approved Eco-Activity",
                "completed_count": min(eco_today, req_eco),
                "required_count": req_eco,
                "completed": eco_today >= req_eco,
                "pending_count": eco_pending_today,
            }
        )
    if req_quiz > 0:
        today_tasks.append(
            {
                "key": "completed_quiz",
                "label": "Completed Daily Quiz",
                "completed_count": min(quiz_today, req_quiz),
                "required_count": req_quiz,
                "completed": quiz_today >= req_quiz,
                "pending_count": 0,
            }
        )

    # Fetch the 4 streak/monthly achievement badges with earned status
    streak_slugs = ["daily-sprout", "7-day-streak", "30-day-rooted", "monthly-champion"]
    awarded_rows = {
        row["badge_id"]: row
        for row in db.student_badges.find({"student_id": student_oid})
    }
    badge_docs = list(db.badges.find({"slug": {"$in": streak_slugs}}).sort("display_order", ASCENDING))

    days_in_cur_month = calendar.monthrange(today_local.year, today_local.month)[1]
    cur_month_prefix = f"{today_local.year:04d}-{today_local.month:02d}"
    cur_month_qualifying = db.daily_completions.count_documents(
        {
            "student_id": student_oid,
            "completion_date": {"$regex": f"^{cur_month_prefix}-"},
            "qualifying_day": True,
        }
    )

    streak_badges: list[dict[str, Any]] = []
    total_badges_earned = db.student_badges.count_documents({"student_id": student_oid})

    for b in badge_docs:
        row = awarded_rows.get(b["_id"])
        earned = row is not None
        slug = b["slug"]
        if earned:
            prog_pct = 100
            prog_label = "Unlocked"
        elif slug == "daily-sprout":
            cur_val = min(1, total_qualifying_days)
            prog_pct = 100 if cur_val >= 1 else 0
            prog_label = f"{cur_val} / 1 day"
        elif slug == "7-day-streak":
            prog_pct = min(100, int((current_streak / 7) * 100))
            prog_label = f"{min(current_streak, 7)} / 7 consecutive days"
        elif slug == "30-day-rooted":
            prog_pct = min(100, int((current_streak / 30) * 100))
            prog_label = f"{min(current_streak, 30)} / 30 consecutive days"
        else:
            prog_pct = min(100, int((cur_month_qualifying / max(1, days_in_cur_month)) * 100))
            prog_label = f"{cur_month_qualifying} / {days_in_cur_month} days in {cur_month_prefix}"

        streak_badges.append(
            {
                "id": str(b["_id"]),
                "slug": slug,
                "badge_name": b["badge_name"],
                "description": b["description"],
                "image_url": b["image_url"],
                "streak_requirement": b.get("streak_requirement"),
                "monthly_requirement": bool(b.get("monthly_requirement", False)),
                "earned": earned,
                "awarded_at": row.get("awarded_at") if row else None,
                "progress_percent": prog_pct,
                "progress_label": prog_label,
            }
        )

    # Compute next milestone cleanly
    next_milestone: Optional[dict[str, Any]] = None
    locked_streak_only = [sb for sb in streak_badges if not sb["earned"] and sb.get("streak_requirement")]
    if locked_streak_only:
        nxt = min(locked_streak_only, key=lambda x: int(x["streak_requirement"]))
        target = int(nxt["streak_requirement"])
        remaining = max(0, target - current_streak)
        msg = (
            "1 more qualifying day to unlock your next badge!"
            if remaining == 1
            else f"{remaining} more qualifying days to unlock {nxt['badge_name']}!"
        )
        next_milestone = {
            "badge_name": nxt["badge_name"],
            "slug": nxt["slug"],
            "image_url": nxt["image_url"],
            "target_days": target,
            "current_days": current_streak,
            "days_remaining": remaining,
            "progress_percent": min(100, int((current_streak / max(1, target)) * 100)),
            "message": msg,
        }
    else:
        monthly_sb = next((sb for sb in streak_badges if sb["slug"] == "monthly-champion" and not sb["earned"]), None)
        if monthly_sb:
            remaining_m = max(0, days_in_cur_month - int(cur_month_qualifying))
            next_milestone = {
                "badge_name": monthly_sb["badge_name"],
                "slug": monthly_sb["slug"],
                "image_url": monthly_sb["image_url"],
                "target_days": days_in_cur_month,
                "current_days": int(cur_month_qualifying),
                "days_remaining": remaining_m,
                "progress_percent": monthly_sb["progress_percent"],
                "message": f"Complete all {days_in_cur_month} days in {cur_month_prefix} ({remaining_m} remaining) for MONTHLY CHAMPION!",
            }

    return {
        "timezone": tz.key,
        "today_date": today_str,
        "current_streak": current_streak,
        "longest_streak": longest_streak,
        "total_qualifying_days": total_qualifying_days,
        "last_qualifying_date": last_qualifying_date,
        "total_badges_earned": int(total_badges_earned),
        "today_status": today_status,
        "today_tasks": today_tasks,
        "daily_config": cfg,
        "next_milestone": next_milestone,
        "streak_badges": streak_badges,
        "qualifying_months": qualifying_months,
        "streak_reset_dates": streak_reset_dates,
    }


def get_student_streak_calendar(
    db: Database,
    student: dict[str, Any],
    *,
    month_str: Optional[str] = None,
    reference_now_utc: Optional[datetime] = None,
) -> dict[str, Any]:
    """Return full month calendar matrix (completed/partial/missed/future/none) in Asia/Kolkata."""
    tz = get_streak_tz()
    now_utc = reference_now_utc or datetime.now(timezone.utc)
    if now_utc.tzinfo is None:
        now_utc = now_utc.replace(tzinfo=timezone.utc)
    today_local = now_utc.astimezone(tz).date()

    if month_str:
        try:
            year_val, month_val = [int(p) for p in month_str.split("-", 1)]
            if not (1 <= month_val <= 12):
                raise ValueError
        except Exception:
            year_val, month_val = today_local.year, today_local.month
    else:
        year_val, month_val = today_local.year, today_local.month

    month_key = f"{year_val:04d}-{month_val:02d}"
    days_in_month = calendar.monthrange(year_val, month_val)[1]
    first_weekday = calendar.monthrange(year_val, month_val)[0]  # 0=Mon .. 6=Sun

    student_oid = student["_id"]
    college_oid = student.get("college_id")
    cfg = get_college_streak_config(db, college_oid)
    overrides = _load_date_overrides(db, college_oid)

    records = {
        rec["completion_date"]: rec
        for rec in db.daily_completions.find(
            {
                "student_id": student_oid,
                "completion_date": {"$regex": f"^{month_key}-"},
            }
        )
    }

    first_completion = db.daily_completions.find_one(
        {"student_id": student_oid},
        sort=[("completion_date", ASCENDING)],
    )
    first_active_date_str = first_completion["completion_date"] if first_completion else None

    days: list[dict[str, Any]] = []
    for day_num in range(1, days_in_month + 1):
        d_obj = date(year_val, month_val, day_num)
        d_str = d_obj.isoformat()
        rec = records.get(d_str)
        req_eco, req_quiz = overrides.get(d_str, (cfg["required_eco_activities"], cfg["required_quizzes"]))
        has_req = req_eco > 0 or req_quiz > 0

        if not has_req:
            status_val = "none"
        elif d_obj > today_local:
            status_val = "future"
        elif rec is not None:
            raw_status = rec.get("daily_completion_status", "missed")
            if d_obj == today_local and raw_status == "pending":
                status_val = "partial" if (rec.get("completed_tasks") or rec.get("eco_approved_count", 0) > 0 or rec.get("quiz_completed_count", 0) > 0) else "future"
            else:
                status_val = raw_status
        elif d_obj == today_local:
            status_val = "future"
        elif first_active_date_str and d_str >= first_active_date_str:
            status_val = "missed"
        else:
            status_val = "none"

        days.append(
            {
                "date": d_str,
                "day": day_num,
                "status": status_val,
                "qualifying_day": bool(rec.get("qualifying_day", False)) if rec else False,
                "eco_approved_count": int(rec.get("eco_approved_count", 0)) if rec else 0,
                "quiz_completed_count": int(rec.get("quiz_completed_count", 0)) if rec else 0,
                "required_eco": req_eco,
                "required_quiz": req_quiz,
                "streak_value": int(rec.get("streak_value", 0)) if rec else 0,
            }
        )

    return {
        "month": month_key,
        "timezone": tz.key,
        "today_date": today_local.isoformat(),
        "first_weekday": first_weekday,
        "days_in_month": days_in_month,
        "days": days,
    }
