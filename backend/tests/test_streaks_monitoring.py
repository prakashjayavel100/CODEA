from __future__ import annotations

from datetime import datetime, timedelta, timezone
import sys
from pathlib import Path

from bson import ObjectId
import mongomock
import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings  # noqa: E402
from app.database.mongodb import get_db, mongo_manager  # noqa: E402
from app.database.seed import seed_reference_data  # noqa: E402
from app.main import app  # noqa: E402
from app.services.badge_service import sync_student_badges  # noqa: E402
from app.services.streak_service import evaluate_student_streaks, get_streak_tz, get_student_streak_calendar  # noqa: E402


@pytest.fixture()
def streak_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    mock_client = mongomock.MongoClient()
    db = mock_client["green_education_streak_test"]
    seed_reference_data(db)

    monkeypatch.setenv("MONGODB_URL", "")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-for-pytest-streak-suite-123456")
    monkeypatch.setenv("ADMIN_SETUP_KEY", "setup-secret-key-123")
    monkeypatch.setenv("STREAK_TIMEZONE", "Asia/Kolkata")
    monkeypatch.setenv("DAILY_REQUIRED_ECO_ACTIVITIES", "1")
    monkeypatch.setenv("DAILY_REQUIRED_QUIZZES", "1")
    get_settings.cache_clear()
    settings = get_settings()
    settings.UPLOAD_DIR = tmp_path / "uploads" / "submissions"
    settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

    mongo_manager.client = mock_client
    mongo_manager.db = db
    mongo_manager.connected = True
    mongo_manager.ensure_indexes()
    monkeypatch.setattr(mongo_manager, "connect", lambda: True)
    monkeypatch.setattr(mongo_manager, "close", lambda: None)

    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app) as test_client:
        yield test_client, db

    app.dependency_overrides.clear()
    get_settings.cache_clear()


def _create_college_and_students(client: TestClient):
    res = client.post(
        "/api/colleges",
        headers={"X-Setup-Key": "setup-secret-key-123"},
        json={
            "college_name": "Streak Eco College",
            "college_code": "SEC-01",
            "college_email": "info@sec.edu",
            "admin_name": "Admin User",
            "admin_email": "admin@sec.edu",
            "password": "AdminPassword123!",
            "address": "Green Road",
            "city": "Coimbatore",
            "state": "Tamil Nadu",
            "latitude": 11.0168,
            "longitude": 76.9558,
            "allowed_radius_meters": 300.0,
        },
    )
    assert res.status_code == 201
    admin_token = client.post(
        "/api/auth/college/login",
        json={"email": "admin@sec.edu", "password": "AdminPassword123!"},
    ).json()["access_token"]
    admin_h = {"Authorization": f"Bearer {admin_token}"}

    for idx in (1, 2):
        r = client.post(
            "/api/college/students",
            headers=admin_h,
            json={
                "full_name": f"Streak Student {idx}",
                "student_id": f"SEC-S{idx}",
                "email": f"s{idx}@sec.edu",
                "password": "StudentPassword123!",
                "institution_type": "College",
                "department_or_class": "CSE" if idx == 1 else "ECE",
                "year_or_class": "2nd Year",
                "city": "Coimbatore",
                "state": "Tamil Nadu",
            },
        )
        assert r.status_code == 201

    t1 = client.post("/api/auth/student/login", json={"email": "s1@sec.edu", "password": "StudentPassword123!"}).json()["access_token"]
    t2 = client.post("/api/auth/student/login", json={"email": "s2@sec.edu", "password": "StudentPassword123!"}).json()["access_token"]
    return admin_h, {"Authorization": f"Bearer {t1}"}, {"Authorization": f"Bearer {t2}"}


def _add_qualifying_day(db, *, student_doc: dict, activity_doc: dict, ist_year: int, ist_month: int, ist_day: int, extra_eco: int = 0):
    ist = get_streak_tz()
    dt_utc = datetime(ist_year, ist_month, ist_day, 10, 30, tzinfo=ist).astimezone(timezone.utc)
    s_oid = student_doc["_id"]
    c_oid = student_doc["college_id"]

    for idx in range(1 + extra_eco):
        sub_id = db.submissions.insert_one(
            {
                "student_id": s_oid,
                "college_id": c_oid,
                "activity_id": activity_doc["_id"],
                "description": f"Clean drive {ist_year}-{ist_month}-{ist_day} #{idx}",
                "before_image_url": "/api/media/fake-before",
                "after_image_url": "/api/media/fake-after",
                "before_annotated_image_url": "/api/media/fake-before-yolo",
                "after_annotated_image_url": "/api/media/fake-after-yolo",
                "yolo_model": "yolo-world-s.onnx",
                "yolo_detection_result": {"before_count": 2, "after_count": 0},
                "before_latitude": 11.0168,
                "before_longitude": 76.9558,
                "before_accuracy": 12.0,
                "before_timestamp": dt_utc,
                "after_latitude": 11.0168,
                "after_longitude": 76.9558,
                "after_accuracy": 10.0,
                "after_timestamp": dt_utc,
                "gps_verification_status": "Passed",
                "ai_model": "qwen/qwen3.8-27b",
                "improvement_score": 88,
                "verification_status": "Approved",
                "points_awarded": 75,
                "created_at": dt_utc,
                "verified_at": dt_utc,
            }
        ).inserted_id
        db.points_transactions.insert_one(
            {
                "student_id": s_oid,
                "submission_id": sub_id,
                "points": 75,
                "transaction_type": "activity_reward",
                "created_at": dt_utc,
            }
        )
        db.students.update_one({"_id": s_oid}, {"$inc": {"total_points": 75, "completed_activities": 1}})

    qa_id = db.quiz_attempts.insert_one(
        {
            "student_id": s_oid,
            "day_number": 1,
            "week_number": 1,
            "topic": "Understanding Our Environment",
            "document_id": ObjectId(),
            "document_version": 1,
            "question_ids": [ObjectId() for _ in range(5)],
            "score": 4,
            "total_questions": 5,
            "earned_points": 25,
            "points_credited": True,
            "completion_status": "completed",
            "started_at": dt_utc,
            "submitted_at": dt_utc,
        }
    ).inserted_id
    db.points_transactions.insert_one(
        {
            "student_id": s_oid,
            "quiz_attempt_id": qa_id,
            "day_number": 1,
            "points": 25,
            "transaction_type": "quiz_reward",
            "created_at": dt_utc,
        }
    )
    db.students.update_one({"_id": s_oid}, {"$inc": {"total_points": 25, "quiz_points": 25, "completed_quizzes": 1}})
    return dt_utc


def test_streak_milestones_reset_monthly_champion_and_idempotency(streak_env):
    client, db = streak_env
    admin_h, s1_h, _ = _create_college_and_students(client)
    s1 = db.students.find_one({"email": "s1@sec.edu"})
    act = db.activities.find_one({"slug": "campus-cleanliness"})
    ist = get_streak_tz()

    # 1. Pending & Rejected activities do NOT qualify for streak
    day1_utc = datetime(2026, 10, 10, 11, 0, tzinfo=ist).astimezone(timezone.utc)
    db.submissions.insert_one(
        {
            "student_id": s1["_id"],
            "college_id": s1["college_id"],
            "activity_id": act["_id"],
            "description": "Rejected test",
            "before_image_url": "/api/media/b1",
            "after_image_url": "/api/media/a1",
            "before_latitude": 11.0168,
            "before_longitude": 76.9558,
            "before_timestamp": day1_utc,
            "after_latitude": 11.0168,
            "after_longitude": 76.9558,
            "after_timestamp": day1_utc,
            "gps_verification_status": "Passed",
            "verification_status": "Rejected",
            "points_awarded": 0,
            "created_at": day1_utc,
        }
    )
    res_rej = evaluate_student_streaks(db, s1["_id"], reference_now_utc=day1_utc)
    assert res_rej["current_streak"] == 0
    assert sync_student_badges(db, s1["_id"]) == []

    # 2. Complete Day 1 (Oct 10) with multiple eco-activities + 1 quiz -> streak == 1, DAILY SPROUT awarded once
    _add_qualifying_day(db, student_doc=s1, activity_doc=act, ist_year=2026, ist_month=10, ist_day=10, extra_eco=2)
    res1 = evaluate_student_streaks(db, s1["_id"], reference_now_utc=day1_utc)
    assert res1["current_streak"] == 1
    assert res1["total_qualifying_days"] == 1
    awarded1 = sync_student_badges(db, s1["_id"])
    assert "DAILY SPROUT" in awarded1

    # Repeated calls do not duplicate streak or badges
    evaluate_student_streaks(db, s1["_id"], reference_now_utc=day1_utc)
    assert sync_student_badges(db, s1["_id"]) == []
    assert db.daily_completions.count_documents({"student_id": s1["_id"], "completion_date": "2026-10-10"}) == 1

    # 3. Complete Day 2 (Oct 11) -> streak == 2
    day2_utc = _add_qualifying_day(db, student_doc=s1, activity_doc=act, ist_year=2026, ist_month=10, ist_day=11)
    res2 = evaluate_student_streaks(db, s1["_id"], reference_now_utc=day2_utc)
    assert res2["current_streak"] == 2

    # 4. Complete Days 3..7 (Oct 12..16) -> 7 DAY STREAK awarded automatically
    last_utc = day2_utc
    for d in range(12, 17):
        last_utc = _add_qualifying_day(db, student_doc=s1, activity_doc=act, ist_year=2026, ist_month=10, ist_day=d)
    res7 = evaluate_student_streaks(db, s1["_id"], reference_now_utc=last_utc)
    assert res7["current_streak"] == 7
    assert res7["longest_streak"] == 7
    awarded7 = sync_student_badges(db, s1["_id"])
    assert "7 DAY STREAK" in awarded7

    # 5. Miss Oct 17, resume on Oct 18 -> current streak resets to 1, longest stays 7!
    oct18_utc = _add_qualifying_day(db, student_doc=s1, activity_doc=act, ist_year=2026, ist_month=10, ist_day=18)
    res_resume = evaluate_student_streaks(db, s1["_id"], reference_now_utc=oct18_utc)
    assert res_resume["current_streak"] == 1
    assert res_resume["longest_streak"] == 7
    assert "2026-10-17" in res_resume["missed_days"]
    assert "2026-10-17" in res_resume["streak_reset_dates"]

    # 6. Complete 29 days in November (Nov 1..29) -> MONTHLY CHAMPION NOT awarded early!
    for d in range(1, 30):
        nov_utc = _add_qualifying_day(db, student_doc=s1, activity_doc=act, ist_year=2026, ist_month=11, ist_day=d)
    res_nov29 = evaluate_student_streaks(db, s1["_id"], reference_now_utc=nov_utc)
    assert res_nov29["current_streak"] == 29
    assert res_nov29["qualifying_months"] == []
    sync_student_badges(db, s1["_id"])
    mc_badge = db.badges.find_one({"slug": "monthly-champion"})
    assert db.student_badges.find_one({"student_id": s1["_id"], "badge_id": mc_badge["_id"]}) is None

    # 7. Complete Nov 30 (30 consecutive days AND full calendar month November) -> BOTH 30 DAY ROOTED & MONTHLY CHAMPION awarded!
    nov30_utc = _add_qualifying_day(db, student_doc=s1, activity_doc=act, ist_year=2026, ist_month=11, ist_day=30)
    res_nov30 = evaluate_student_streaks(db, s1["_id"], reference_now_utc=nov30_utc)
    assert res_nov30["current_streak"] == 30
    assert res_nov30["longest_streak"] == 30
    assert "2026-11" in res_nov30["qualifying_months"]
    awarded30 = sync_student_badges(db, s1["_id"])
    assert "30 DAY ROOTED" in awarded30
    assert "MONTHLY CHAMPION" in awarded30

    # Verify calendar API renders month grid cleanly
    cal_oct = get_student_streak_calendar(db, s1, month_str="2026-10", reference_now_utc=nov30_utc)
    oct10_cell = next(c for c in cal_oct["days"] if c["date"] == "2026-10-10")
    oct17_cell = next(c for c in cal_oct["days"] if c["date"] == "2026-10-17")
    assert oct10_cell["status"] == "completed"
    assert oct17_cell["status"] == "missed"


def test_student_streak_and_admin_monitoring_apis(streak_env):
    client, db = streak_env
    admin_h, s1_h, s2_h = _create_college_and_students(client)
    s1 = db.students.find_one({"email": "s1@sec.edu"})
    act = db.activities.find_one({"slug": "campus-cleanliness"})

    now_utc = datetime.now(timezone.utc)
    ist_today = now_utc.astimezone(get_streak_tz()).date()
    _add_qualifying_day(db, student_doc=s1, activity_doc=act, ist_year=ist_today.year, ist_month=ist_today.month, ist_day=ist_today.day)
    evaluate_student_streaks(db, s1["_id"], reference_now_utc=now_utc)
    sync_student_badges(db, s1["_id"])

    # Student can access own streak & dashboard; cannot access admin monitoring
    my_streak = client.get("/api/streaks/me", headers=s1_h)
    assert my_streak.status_code == 200
    assert my_streak.json()["current_streak"] == 1
    assert len(my_streak.json()["streak_badges"]) == 4

    cal_res = client.get("/api/streaks/calendar", headers=s1_h)
    assert cal_res.status_code == 200

    dash_res = client.get("/api/dashboard/me", headers=s1_h)
    assert dash_res.status_code == 200
    assert dash_res.json()["streak_summary"]["current_streak"] == 1

    # Security: student cannot access admin monitoring endpoints
    assert client.get("/api/admin/monitoring/students", headers=s1_h).status_code == 403
    assert client.get(f"/api/admin/monitoring/students/{str(s1['_id'])}", headers=s2_h).status_code == 403

    # Admin filters & search
    mon_list = client.get(
        "/api/admin/monitoring/students",
        headers=admin_h,
        params={"search": "SEC-S1", "badge_slug": "daily-sprout", "streak_filter": "active"},
    )
    assert mon_list.status_code == 200
    assert mon_list.json()["total_count"] == 1

    # Admin complete monitoring detail inspection
    detail = client.get(f"/api/admin/monitoring/students/{str(s1['_id'])}", headers=admin_h)
    assert detail.status_code == 200
    body = detail.json()
    assert body["overview"]["total_points"] == 100
    assert len(body["activities"]) == 1
    assert body["activities"][0]["before_annotated_image_url"] == "/api/media/fake-before-yolo"
    assert len(body["quizzes"]) == 1
    assert body["quizzes"][0]["earned_points"] == 25
    assert body["points"]["total_points"] == 100
    assert body["points"]["eco_activity_points"] == 75
    assert body["points"]["quiz_points"] == 25
    assert body["streaks"]["summary"]["current_streak"] == 1
    earned_slugs = {b["slug"] for b in body["badges"]["earned_badges"]}
    assert "daily-sprout" in earned_slugs

    # Admin updates daily streak requirements
    cfg_upd = client.put(
        "/api/admin/monitoring/streak-config",
        headers=admin_h,
        json={"required_eco_activities": 2, "required_quizzes": 1},
    )
    assert cfg_upd.status_code == 200
    assert cfg_upd.json()["required_eco_activities"] == 2
