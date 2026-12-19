from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import secrets
from typing import Any, Optional
from zoneinfo import ZoneInfo

from bson import ObjectId
from pymongo import ASCENDING, DESCENDING, ReturnDocument
from pymongo.database import Database

from app.config import get_settings
from app.services.badge_service import sync_student_badges
from app.services.leaderboard_service import compute_student_rank
from app.services.points_service import award_points_for_quiz_attempt
from app.services.quiz_generation_service import (
    _content_tokens,
    _is_near_duplicate,
    _normalize_question_key,
    ensure_day_question_pool,
)
from app.services.rag_pdf_service import get_active_curriculum_version, retrieve_day_chunks
from app.services.streak_service import evaluate_student_streaks

_SYS_RNG = secrets.SystemRandom()


def _serialize_attempt(
    doc: dict[str, Any],
    *,
    include_results: bool = True,
    updated_total_points: Optional[int] = None,
    updated_quiz_points: Optional[int] = None,
    updated_rank: Optional[int] = None,
) -> dict[str, Any]:
    is_completed = doc.get("completion_status") == "completed"
    score = int(doc.get("score", 0))
    total_q = int(doc.get("total_questions", len(doc.get("question_ids", []))))
    accuracy = round((score / total_q) * 100.0, 1) if total_q > 0 else 0.0

    results: list[dict[str, Any]] = []
    if include_results and is_completed:
        selected_map: dict[str, str] = doc.get("selected_answers") or {}
        correct_map: dict[str, str] = doc.get("correct_answers") or {}
        explanation_map: dict[str, str] = doc.get("explanations") or {}
        question_texts: dict[str, str] = doc.get("question_texts") or {}
        option_orders: dict[str, list[str]] = doc.get("option_orders") or {}

        for q_oid in doc.get("question_ids", []):
            qid = str(q_oid)
            sel = selected_map.get(qid)
            cor = correct_map.get(qid, "")
            results.append(
                {
                    "question_id": qid,
                    "question": question_texts.get(qid, ""),
                    "options": option_orders.get(qid, []),
                    "selected_answer": sel,
                    "correct_answer": cor,
                    "is_correct": bool(sel is not None and sel == cor),
                    "explanation": explanation_map.get(qid, ""),
                }
            )

    return {
        "attempt_id": str(doc["_id"]),
        "day_number": int(doc.get("day_number", 1)),
        "week_number": int(doc.get("week_number", 1)),
        "topic": doc.get("topic", ""),
        "document_id": str(doc["document_id"]),
        "document_version": int(doc.get("document_version", 1)),
        "score": score,
        "total_questions": total_q,
        "accuracy_percent": accuracy,
        "earned_points": int(doc.get("earned_points", 0)),
        "completion_status": doc.get("completion_status", "in_progress"),
        "submitted_at": doc.get("submitted_at"),
        "started_at": doc.get("started_at"),
        "results": results,
        "updated_total_points": updated_total_points,
        "updated_quiz_points": updated_quiz_points,
        "updated_rank": updated_rank,
    }


def get_quiz_schedule(db: Database) -> dict[str, Any]:
    """Return global daily schedule enriched with per-day question counts."""
    schedule = db.quiz_daily_schedule.find_one({"scope": "global"})
    active_ver = get_active_curriculum_version(db)

    if not schedule or not active_ver:
        return {
            "active_day": 1,
            "active_week": 1,
            "active_topic": "No active curriculum PDF uploaded yet",
            "document_id": None,
            "document_title": None,
            "document_version": None,
            "total_days": 0,
            "schedule_days": [],
            "updated_at": schedule.get("updated_at") if schedule else None,
        }

    doc_oid = active_ver["document_id"]
    ver_num = int(active_ver["version"])

    # Count active pool questions per day for the active curriculum version
    counts_by_day: dict[int, int] = {}
    for q in db.quiz_questions.find(
        {"document_id": doc_oid, "document_version": ver_num, "is_active": True},
        {"day_number": 1},
    ):
        d_num = int(q["day_number"])
        counts_by_day[d_num] = counts_by_day.get(d_num, 0) + 1

    days_list = sorted(schedule.get("days", []), key=lambda item: int(item["day_number"]))
    enriched_days = []
    active_day = int(schedule.get("active_day", 1))
    if schedule.get("auto_advance") and schedule.get("schedule_start_date") and days_list:
        try:
            tz = ZoneInfo(get_settings().STREAK_TIMEZONE)
            today_ist = datetime.now(timezone.utc).astimezone(tz).date()
            start_dt = date.fromisoformat(str(schedule["schedule_start_date"]))
            elapsed = max(0, (today_ist - start_dt).days)
            active_day = int(days_list[elapsed % len(days_list)]["day_number"])
        except Exception:
            pass
    active_week = 1
    active_topic = "Daily Environmental Lesson"

    for item in days_list:
        d_num = int(item["day_number"])
        w_num = int(item.get("week_number", 1))
        topic = item.get("topic", f"Day {d_num}")
        enriched_days.append(
            {
                "day_number": d_num,
                "week_number": w_num,
                "topic": topic,
                "chunk_count": int(item.get("chunk_count", 0)),
                "question_count": counts_by_day.get(d_num, 0),
            }
        )
        if d_num == active_day:
            active_week = w_num
            active_topic = topic

    return {
        "active_day": active_day,
        "active_week": active_week,
        "active_topic": active_topic,
        "document_id": str(doc_oid),
        "document_title": schedule.get("document_title") or active_ver.get("title"),
        "document_version": ver_num,
        "total_days": len(enriched_days),
        "schedule_days": enriched_days,
        "updated_at": schedule.get("updated_at"),
    }


def update_active_learning_day(db: Database, *, active_day: int) -> dict[str, Any]:
    """Update the configured active learning day (1-30) in quiz_daily_schedule."""
    schedule = db.quiz_daily_schedule.find_one({"scope": "global"})
    if not schedule or not schedule.get("days"):
        raise ValueError("Upload and index an environmental learning PDF before configuring the active day.")

    valid_days = {int(d["day_number"]) for d in schedule["days"]}
    if int(active_day) not in valid_days:
        raise ValueError(f"Day {active_day} does not exist in the active PDF curriculum.")

    days_sorted = sorted(schedule["days"], key=lambda item: int(item["day_number"]))
    day_index = next(
        (idx for idx, item in enumerate(days_sorted) if int(item["day_number"]) == int(active_day)),
        0,
    )
    now = datetime.now(timezone.utc)
    tz = ZoneInfo(get_settings().STREAK_TIMEZONE)
    aligned_start = (now.astimezone(tz).date() - timedelta(days=day_index)).isoformat()
    db.quiz_daily_schedule.update_one(
        {"scope": "global"},
        {
            "$set": {
                "active_day": int(active_day),
                "auto_advance": True,
                "schedule_start_date": aligned_start,
                "updated_at": now,
            }
        },
    )
    return get_quiz_schedule(db)


def get_student_today_overview(
    db: Database,
    *,
    student: dict[str, Any],
    day_number: Optional[int] = None,
) -> dict[str, Any]:
    """Return active or selected day's topic metadata, quiz settings, and student attempt history."""
    settings = get_settings()
    schedule_data = get_quiz_schedule(db)
    active_ver = get_active_curriculum_version(db)
    student_oid = student["_id"]

    previous_docs = list(
        db.quiz_attempts.find({"student_id": student_oid, "completion_status": "completed"})
        .sort("submitted_at", DESCENDING)
        .limit(20)
    )
    previous_attempts = [_serialize_attempt(doc, include_results=True) for doc in previous_docs]

    max_points = (
        int(settings.QUIZ_QUESTIONS_PER_ATTEMPT) * int(settings.QUIZ_POINTS_PER_CORRECT)
        + int(settings.QUIZ_COMPLETION_BONUS_POINTS)
    )

    if not active_ver or not schedule_data.get("document_id"):
        return {
            "has_active_document": False,
            "quiz_available": False,
            "unavailable_reason": "No environmental learning PDF has been uploaded by the admin yet.",
            "day_number": 1,
            "week_number": 1,
            "topic": "Daily Environmental Quiz",
            "document_id": None,
            "document_title": None,
            "document_version": None,
            "learning_portion": "",
            "learning_chunks": [],
            "available_topics": [],
            "questions_per_attempt": int(settings.QUIZ_QUESTIONS_PER_ATTEMPT),
            "pool_size": 0,
            "time_limit_seconds": int(settings.QUIZ_TIME_LIMIT_SECONDS),
            "points_per_correct": int(settings.QUIZ_POINTS_PER_CORRECT),
            "completion_bonus_points": int(settings.QUIZ_COMPLETION_BONUS_POINTS),
            "max_points": max_points,
            "student_total_points": int(student.get("total_points", 0)),
            "student_quiz_points": int(student.get("quiz_points", 0)),
            "student_completed_quizzes": int(student.get("completed_quizzes", 0)),
            "completed_today": False,
            "latest_today_attempt": None,
            "previous_attempts": previous_attempts,
        }

    doc_oid = active_ver["document_id"]
    ver_num = int(active_ver["version"])
    active_day_num = int(schedule_data["active_day"])

    # Build completed/best-score summary per day for current version so student can browse all topics cleanly
    best_score_by_day: dict[int, int] = {}
    for att in db.quiz_attempts.find(
        {
            "student_id": student_oid,
            "document_id": doc_oid,
            "document_version": ver_num,
            "completion_status": "completed",
        },
        {"day_number": 1, "score": 1},
    ):
        d = int(att["day_number"])
        sc = int(att.get("score", 0))
        if d not in best_score_by_day or sc > best_score_by_day[d]:
            best_score_by_day[d] = sc

    schedule_days = schedule_data.get("schedule_days", [])
    day_map = {int(item["day_number"]): item for item in schedule_days}

    day_num = active_day_num
    selected_day_info = day_map.get(day_num, {})
    selected_week = int(selected_day_info.get("week_number", schedule_data["active_week"]))
    selected_topic = selected_day_info.get("topic", schedule_data["active_topic"])

    available_topics = [
        {
            "day_number": int(item["day_number"]),
            "week_number": int(item["week_number"]),
            "topic": item["topic"],
            "is_active_today": int(item["day_number"]) == active_day_num,
            "completed": int(item["day_number"]) in best_score_by_day,
            "best_score": best_score_by_day.get(int(item["day_number"])),
        }
        for item in schedule_days
    ]

    day_chunks = retrieve_day_chunks(
        db,
        document_id=doc_oid,
        document_version=ver_num,
        day_number=day_num,
        query_text=None,
        top_k=50,
    )
    learning_chunks = [
        {
            "chunk_index": int(ch["chunk_index"]),
            "source_page": int(ch["source_page"]),
            "content": ch["content"],
        }
        for ch in day_chunks
    ]
    learning_portion = "\n\n".join(ch["content"] for ch in day_chunks)

    pool_size = db.quiz_questions.count_documents(
        {
            "document_id": doc_oid,
            "document_version": ver_num,
            "day_number": day_num,
            "is_active": True,
        }
    )

    today_attempt_doc = db.quiz_attempts.find_one(
        {
            "student_id": student_oid,
            "document_id": doc_oid,
            "document_version": ver_num,
            "day_number": day_num,
            "completion_status": "completed",
        },
        sort=[("submitted_at", DESCENDING)],
    )

    return {
        "has_active_document": True,
        "quiz_available": len(day_chunks) > 0,
        "unavailable_reason": None if day_chunks else f"No study chunks indexed for Day {day_num}.",
        "day_number": day_num,
        "week_number": selected_week,
        "topic": selected_topic,
        "document_id": str(doc_oid),
        "document_title": schedule_data.get("document_title"),
        "document_version": ver_num,
        "learning_portion": learning_portion,
        "learning_chunks": learning_chunks,
        "available_topics": available_topics,
        "questions_per_attempt": int(settings.QUIZ_QUESTIONS_PER_ATTEMPT),
        "pool_size": int(pool_size),
        "time_limit_seconds": int(settings.QUIZ_TIME_LIMIT_SECONDS),
        "points_per_correct": int(settings.QUIZ_POINTS_PER_CORRECT),
        "completion_bonus_points": int(settings.QUIZ_COMPLETION_BONUS_POINTS),
        "max_points": max_points,
        "student_total_points": int(student.get("total_points", 0)),
        "student_quiz_points": int(student.get("quiz_points", 0)),
        "student_completed_quizzes": int(student.get("completed_quizzes", 0)),
        "completed_today": today_attempt_doc is not None,
        "latest_today_attempt": (
            _serialize_attempt(today_attempt_doc, include_results=True) if today_attempt_doc else None
        ),
        "previous_attempts": previous_attempts,
    }


def start_student_quiz(
    db: Database,
    *,
    student: dict[str, Any],
    day_number: Optional[int] = None,
) -> dict[str, Any]:
    """Build a personalized non-repeating, option-shuffled quiz attempt for the chosen or active day."""
    settings = get_settings()
    active_ver = get_active_curriculum_version(db)
    schedule_data = get_quiz_schedule(db)

    if not active_ver or not schedule_data.get("document_id"):
        raise ValueError("No active curriculum PDF has been indexed yet.")

    doc_oid = active_ver["document_id"]
    ver_num = int(active_ver["version"])
    schedule_days = schedule_data.get("schedule_days", [])
    day_map = {int(item["day_number"]): item for item in schedule_days}

    active_day_num = int(schedule_data["active_day"])
    if day_number is not None and int(day_number) != active_day_num:
        raise ValueError(f"Only today's scheduled Day {active_day_num} topic is open for testing.")

    day_num = active_day_num
    week_num = int(day_map.get(day_num, {}).get("week_number", schedule_data["active_week"]))
    topic = day_map.get(day_num, {}).get("topic", schedule_data["active_topic"])
    student_oid = student["_id"]

    already_completed = db.quiz_attempts.find_one(
        {
            "student_id": student_oid,
            "document_id": doc_oid,
            "document_version": ver_num,
            "day_number": day_num,
            "completion_status": "completed",
        },
        {"_id": 1},
    )
    if already_completed is not None:
        raise ValueError(
            f"You have already completed today's Day {day_num} quiz. Only one quiz attempt is allowed per day."
        )

    # Gather question IDs already attempted by this student on this day+version to avoid repetition
    prior_attempts = list(
        db.quiz_attempts.find(
            {
                "student_id": student_oid,
                "document_id": doc_oid,
                "document_version": ver_num,
                "day_number": day_num,
            },
            {"question_ids": 1},
        )
    )
    attempted_qids: set[str] = set()
    for att in prior_attempts:
        for q_oid in att.get("question_ids", []):
            attempted_qids.add(str(q_oid))

    pool = ensure_day_question_pool(
        db,
        document_id=doc_oid,
        document_version=ver_num,
        day_number=day_num,
        min_required=int(settings.QUIZ_QUESTIONS_PER_ATTEMPT),
        avoid_question_ids=attempted_qids,
    )
    if not pool:
        raise ValueError(f"Could not prepare questions for Day {day_num}.")

    desired_count = min(int(settings.QUIZ_QUESTIONS_PER_ATTEMPT), len(pool))
    unseen = [q for q in pool if str(q["_id"]) not in attempted_qids]
    seen = [q for q in pool if str(q["_id"]) in attempted_qids]

    _SYS_RNG.shuffle(unseen)
    _SYS_RNG.shuffle(seen)
    candidates = unseen + seen

    chosen: list[dict[str, Any]] = []
    chosen_sigs: list[tuple[str, set[str], str]] = []
    leftovers: list[dict[str, Any]] = []

    for q in candidates:
        if len(chosen) >= desired_count:
            break
        q_text = q.get("question", "")
        q_ans = q.get("correct_answer", "")
        if _is_near_duplicate(q_text, q_ans, chosen_sigs):
            leftovers.append(q)
            continue
        chosen.append(q)
        chosen_sigs.append(
            (
                _normalize_question_key(q_text),
                _content_tokens(q_text),
                _normalize_question_key(q_ans),
            )
        )

    # Only fall back to leftovers if total unique concepts in pool < desired_count
    if len(chosen) < desired_count and leftovers:
        seen_ids = {str(item["_id"]) for item in chosen}
        for q in leftovers:
            if len(chosen) >= desired_count:
                break
            if str(q["_id"]) not in seen_ids:
                chosen.append(q)
                seen_ids.add(str(q["_id"]))

    # Shuffle question order AND option order per student attempt using cryptographic RNG
    _SYS_RNG.shuffle(chosen)

    question_oids: list[ObjectId] = []
    public_questions: list[dict[str, Any]] = []
    correct_answers: dict[str, str] = {}
    explanations: dict[str, str] = {}
    question_texts: dict[str, str] = {}
    option_orders: dict[str, list[str]] = {}

    for q in chosen:
        qid = str(q["_id"])
        shuffled_opts = list(q.get("options", []))
        _SYS_RNG.shuffle(shuffled_opts)

        question_oids.append(q["_id"])
        correct_answers[qid] = q["correct_answer"]
        explanations[qid] = q.get("explanation", "")
        question_texts[qid] = q["question"]
        option_orders[qid] = shuffled_opts

        public_questions.append(
            {
                "question_id": qid,
                "question": q["question"],
                "options": shuffled_opts,
            }
        )

    now = datetime.now(timezone.utc)
    time_limit = int(settings.QUIZ_TIME_LIMIT_SECONDS)
    expires_at = now + timedelta(seconds=time_limit)

    attempt_doc = {
        "student_id": student_oid,
        "day_number": day_num,
        "week_number": week_num,
        "topic": topic,
        "document_id": doc_oid,
        "document_version": ver_num,
        "question_ids": question_oids,
        "question_texts": question_texts,
        "option_orders": option_orders,
        "correct_answers": correct_answers,
        "explanations": explanations,
        "selected_answers": {},
        "score": 0,
        "total_questions": len(question_oids),
        "earned_points": 0,
        "points_credited": False,
        "completion_status": "in_progress",
        "started_at": now,
        "expires_at": expires_at,
        "submitted_at": None,
    }
    res = db.quiz_attempts.insert_one(attempt_doc)

    return {
        "attempt_id": str(res.inserted_id),
        "day_number": day_num,
        "week_number": week_num,
        "topic": topic,
        "document_id": str(doc_oid),
        "document_version": ver_num,
        "total_questions": len(question_oids),
        "time_limit_seconds": time_limit,
        "questions": public_questions,
        "started_at": now,
        "expires_at": expires_at,
    }


def submit_student_quiz(
    db: Database,
    *,
    attempt_oid: ObjectId,
    student: dict[str, Any],
    answers: dict[str, str],
) -> dict[str, Any]:
    """Grade student quiz answers server-side and award points atomically once."""
    settings = get_settings()
    student_oid = student["_id"]

    existing = db.quiz_attempts.find_one({"_id": attempt_oid})
    if not existing:
        raise LookupError("Quiz attempt not found.")
    if existing["student_id"] != student_oid:
        raise PermissionError("You are not authorized to submit this quiz attempt.")
    if existing.get("completion_status") == "completed":
        raise FileExistsError("This quiz attempt has already been submitted.")

    correct_map: dict[str, str] = existing.get("correct_answers") or {}
    valid_qids = {str(q_oid) for q_oid in existing.get("question_ids", [])}

    sanitized_selected: dict[str, str] = {}
    score = 0
    for qid in valid_qids:
        chosen = answers.get(qid)
        if isinstance(chosen, str) and chosen.strip():
            sanitized_selected[qid] = chosen
            if chosen == correct_map.get(qid):
                score += 1

    total_q = int(existing.get("total_questions", len(valid_qids)))
    now = datetime.now(timezone.utc)

    # Prevent infinite farming by checking whether this student already received points for this day + version
    already_rewarded_day = db.quiz_attempts.find_one(
        {
            "student_id": student_oid,
            "document_id": existing["document_id"],
            "document_version": int(existing["document_version"]),
            "day_number": int(existing["day_number"]),
            "points_credited": True,
            "_id": {"$ne": attempt_oid},
        }
    )

    if already_rewarded_day is not None or score == 0:
        points_to_award = 0
    else:
        bonus = (
            int(settings.QUIZ_COMPLETION_BONUS_POINTS)
            if score >= max(1, (total_q + 1) // 2)
            else 0
        )
        points_to_award = score * int(settings.QUIZ_POINTS_PER_CORRECT) + bonus

    claimed = db.quiz_attempts.find_one_and_update(
        {
            "_id": attempt_oid,
            "student_id": student_oid,
            "completion_status": "in_progress",
        },
        {
            "$set": {
                "selected_answers": sanitized_selected,
                "score": int(score),
                "completion_status": "completed",
                "submitted_at": now,
                "earned_points": int(points_to_award),
            }
        },
        return_document=ReturnDocument.AFTER,
    )

    if claimed is None:
        raise FileExistsError("This quiz attempt has already been submitted.")

    if points_to_award > 0:
        award_points_for_quiz_attempt(
            db,
            attempt_oid=attempt_oid,
            student_oid=student_oid,
            points=points_to_award,
            day_number=int(claimed["day_number"]),
        )
        claimed = db.quiz_attempts.find_one({"_id": attempt_oid}) or claimed
    else:
        # Even a practice retake quiz on a new calendar day safely updates daily quiz completion & streaks idempotently
        evaluate_student_streaks(db, student_oid)
        sync_student_badges(db, student_oid)

    refreshed_student = db.students.find_one({"_id": student_oid}) or student
    updated_rank = compute_student_rank(db, refreshed_student, college_only=True)

    return _serialize_attempt(
        claimed,
        include_results=True,
        updated_total_points=int(refreshed_student.get("total_points", 0)),
        updated_quiz_points=int(refreshed_student.get("quiz_points", 0)),
        updated_rank=updated_rank,
    )


def get_student_attempts_history(db: Database, *, student_oid: ObjectId) -> list[dict[str, Any]]:
    docs = list(
        db.quiz_attempts.find({"student_id": student_oid, "completion_status": "completed"})
        .sort("submitted_at", DESCENDING)
        .limit(50)
    )
    return [_serialize_attempt(doc, include_results=True) for doc in docs]


def get_student_attempt_detail(
    db: Database,
    *,
    attempt_oid: ObjectId,
    student_oid: ObjectId,
) -> dict[str, Any]:
    doc = db.quiz_attempts.find_one({"_id": attempt_oid})
    if not doc:
        raise LookupError("Quiz attempt not found.")
    if doc["student_id"] != student_oid:
        raise PermissionError("You are not authorized to access this quiz attempt.")
    # Never expose answer keys before completion
    include_results = doc.get("completion_status") == "completed"
    return _serialize_attempt(doc, include_results=include_results)
