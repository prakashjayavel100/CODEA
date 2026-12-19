from __future__ import annotations

import io
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import mongomock
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from PIL import Image

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings  # noqa: E402
from app.database.mongodb import get_db, mongo_manager  # noqa: E402
from app.database.seed import seed_reference_data  # noqa: E402
from app.main import app  # noqa: E402
from app.services.gps_service import haversine_distance_meters, verify_gps_captures  # noqa: E402


def _make_png(color: tuple[int, int, int], size: tuple[int, int] = (160, 160)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, color=color).save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    mock_client = mongomock.MongoClient()
    db = mock_client["green_education_test"]
    seed_reference_data(db)

    monkeypatch.setenv("MONGODB_URL", "")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-for-pytest-suite-only-123456")
    monkeypatch.setenv("ADMIN_SETUP_KEY", "setup-secret-key-123")
    monkeypatch.setenv("GROQ_API_KEY", "test-groq-key")
    monkeypatch.setenv("GROQ_MODEL", "qwen/qwen3.8-27b")
    monkeypatch.setenv("MAX_GPS_ACCURACY_METERS", "50")
    monkeypatch.setenv("SAME_LOCATION_MAX_DISTANCE_METERS", "50")
    monkeypatch.setenv("MIN_CLEANING_SCORE", "60")
    get_settings.cache_clear()
    settings = get_settings()
    settings.UPLOAD_DIR = tmp_path / "uploads" / "submissions"
    settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

    mongo_manager.client = mock_client
    mongo_manager.db = db
    mongo_manager.connected = True
    monkeypatch.setattr(mongo_manager, "connect", lambda: True)
    monkeypatch.setattr(mongo_manager, "close", lambda: None)

    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
    get_settings.cache_clear()


def _mock_groq_json(monkeypatch: pytest.MonkeyPatch, payload: dict | str, status_code: int = 200):
    class MockResp:
        def __init__(self):
            self.status_code = status_code

        def json(self):
            content = payload if isinstance(payload, str) else json.dumps(payload)
            return {"choices": [{"message": {"content": content}}]}

    class MockClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, *args, **kwargs):
            return MockResp()

    monkeypatch.setattr("app.services.ai_verification_service.httpx.Client", MockClient)


def _create_college_and_login(
    client: TestClient,
    code: str = "GVEC-01",
    admin_email: str = "admin1@college.edu",
    lat: float = 12.9716,
    lon: float = 77.5946,
) -> tuple[str, dict]:
    res = client.post(
        "/api/colleges",
        headers={"X-Setup-Key": "setup-secret-key-123"},
        json={
            "college_name": f"Eco College {code}",
            "college_code": code,
            "college_email": f"info.{code.lower()}@college.edu",
            "admin_name": "Admin User",
            "admin_email": admin_email,
            "password": "AdminPassword123!",
            "address": "123 Campus Road",
            "city": "Bengaluru",
            "state": "Karnataka",
            "latitude": lat,
            "longitude": lon,
            "allowed_radius_meters": 300.0,
        },
    )
    assert res.status_code == 201, res.text

    login_res = client.post(
        "/api/auth/college/login",
        json={"email": admin_email, "password": "AdminPassword123!"},
    )
    assert login_res.status_code == 200, login_res.text
    body = login_res.json()
    return body["access_token"], body["college"]


def _create_student_and_login(
    client: TestClient,
    admin_token: str,
    suffix: str = "1",
) -> tuple[str, dict]:
    create_res = client.post(
        "/api/college/students",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "full_name": f"Student {suffix}",
            "student_id": f"STU-2026-0{suffix}",
            "email": f"student{suffix}@college.edu",
            "password": "StudentPassword123!",
            "institution_type": "College",
            "department_or_class": "Environmental Science",
            "year_or_class": "2nd Year",
            "city": "Bengaluru",
            "state": "Karnataka",
        },
    )
    assert create_res.status_code == 201, create_res.text

    login_res = client.post(
        "/api/auth/student/login",
        json={"email": f"student{suffix}@college.edu", "password": "StudentPassword123!"},
    )
    assert login_res.status_code == 200, login_res.text
    body = login_res.json()
    return body["access_token"], body["student"]


def _submit_pair(
    client: TestClient,
    token: str,
    activity_id: str,
    color_before: tuple[int, int, int],
    color_after: tuple[int, int, int],
    *,
    desc: str = "Campus environmental activity submission",
    b_lat: str | None = "12.9716",
    b_lon: str | None = "77.5946",
    b_acc: str | None = "12",
    a_lat: str | None = "12.9717",
    a_lon: str | None = "77.5947",
    a_acc: str | None = "12",
):
    now = datetime.now(timezone.utc)
    data: dict[str, str] = {
        "activity_id": activity_id,
        "description": desc,
        "before_timestamp": now.isoformat(),
        "after_timestamp": (now + timedelta(minutes=6)).isoformat(),
    }
    if b_lat is not None:
        data["before_latitude"] = b_lat
    if b_lon is not None:
        data["before_longitude"] = b_lon
    if b_acc is not None:
        data["before_accuracy"] = b_acc
    if a_lat is not None:
        data["after_latitude"] = a_lat
    if a_lon is not None:
        data["after_longitude"] = a_lon
    if a_acc is not None:
        data["after_accuracy"] = a_acc

    return client.post(
        "/api/submissions",
        headers={"Authorization": f"Bearer {token}"},
        data=data,
        files={
            "before_image": ("before.png", _make_png(color_before), "image/png"),
            "after_image": ("after.png", _make_png(color_after), "image/png"),
        },
    )


def test_gps_haversine_and_all_geofence_failures(client: TestClient):
    now = datetime.now(timezone.utc)
    assert haversine_distance_meters(12.9716, 77.5946, 12.9716, 77.5946) == 0.0

    # 1. Both inside 300m & within 50m of each other & accuracy <= 50m -> pass
    ok = verify_gps_captures(
        college_lat=12.9716,
        college_lon=77.5946,
        allowed_radius_meters=300.0,
        before_lat=12.9718,
        before_lon=77.5947,
        before_accuracy=15.0,
        before_timestamp=now,
        after_lat=12.9719,
        after_lon=77.5948,
        after_accuracy=12.0,
        after_timestamp=now + timedelta(minutes=5),
    )
    assert ok.passed is True

    # 2. Before outside radius
    before_out = verify_gps_captures(
        college_lat=12.9716,
        college_lon=77.5946,
        allowed_radius_meters=300.0,
        before_lat=12.9820,
        before_lon=77.5946,
        before_accuracy=10.0,
        before_timestamp=now,
        after_lat=12.9717,
        after_lon=77.5946,
        after_accuracy=10.0,
        after_timestamp=now + timedelta(minutes=3),
    )
    assert before_out.passed is False
    assert before_out.status == "Failed Verification"

    # 3. After outside radius
    after_out = verify_gps_captures(
        college_lat=12.9716,
        college_lon=77.5946,
        allowed_radius_meters=300.0,
        before_lat=12.9716,
        before_lon=77.5946,
        before_accuracy=10.0,
        before_timestamp=now,
        after_lat=12.9820,
        after_lon=77.5946,
        after_accuracy=10.0,
        after_timestamp=now + timedelta(minutes=3),
    )
    assert after_out.passed is False
    assert after_out.status == "Failed Verification"

    # 4. Poor GPS accuracy (> 50m)
    poor_acc = verify_gps_captures(
        college_lat=12.9716,
        college_lon=77.5946,
        allowed_radius_meters=300.0,
        before_lat=12.9716,
        before_lon=77.5946,
        before_accuracy=120.0,
        before_timestamp=now,
        after_lat=12.9717,
        after_lon=77.5947,
        after_accuracy=12.0,
        after_timestamp=now + timedelta(minutes=3),
    )
    assert poor_acc.passed is False
    assert poor_acc.status == "Failed Verification"
    assert "accuracy is insufficient" in poor_acc.reason

    # 4b. Indoor/Wi-Fi accuracy (94m) inside campus passes when college custom accuracy limit is 150m
    indoor_ok = verify_gps_captures(
        college_lat=12.9716,
        college_lon=77.5946,
        allowed_radius_meters=500.0,
        before_lat=12.9716,
        before_lon=77.5946,
        before_accuracy=94.0,
        before_timestamp=now,
        after_lat=12.9716,
        after_lon=77.5946,
        after_accuracy=94.0,
        after_timestamp=now + timedelta(minutes=3),
        max_accuracy_meters=150.0,
    )
    assert indoor_ok.passed is True

    # 5. Missing coordinates via API -> Failed Verification, 0 points
    admin_token, _ = _create_college_and_login(client, code="GPS-C", admin_email="gps@college.edu")
    s_token, _ = _create_student_and_login(client, admin_token, suffix="9")
    acts = client.get("/api/activities").json()
    missing_res = _submit_pair(
        client,
        s_token,
        acts[0]["id"],
        (10, 20, 30),
        (40, 50, 60),
        b_lat=None,
        b_lon=None,
    )
    assert missing_res.status_code == 201
    assert missing_res.json()["verification_status"] == "Failed Verification"
    assert missing_res.json()["points_awarded"] == 0

    # 6. Before and after > 50m apart
    far_apart = _submit_pair(
        client,
        s_token,
        acts[0]["id"],
        (11, 21, 31),
        (41, 51, 61),
        b_lat="12.9710",
        a_lat="12.9720",
    )
    assert far_apart.status_code == 201
    assert far_apart.json()["verification_status"] == "Failed Verification"
    assert "same-location limit" in far_apart.json()["rejection_reason"]


def test_activity_matching_before_after_and_non_cleaning_rules(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
):
    admin_token, _ = _create_college_and_login(client, code="AI-C", admin_email="ai@college.edu")
    s_token, _ = _create_student_and_login(client, admin_token, suffix="1")
    h_s = {"Authorization": f"Bearer {s_token}"}

    activities = {a["slug"]: a for a in client.get("/api/activities").json()}
    plastic_id = activities["plastic-collection"]["id"]
    segregation_id = activities["waste-segregation"]["id"]
    tree_id = activities["tree-plantation"]["id"]

    # A1. Correct plastic collection -> Approved (+50 pts)
    _mock_groq_json(
        monkeypatch,
        {
            "activity_match": True,
            "same_location_visual_match": True,
            "detected_activity": "Plastic Collection",
            "before_condition": "Plastic bottles scattered on tiled floor",
            "after_condition": "Floor cleared and plastic bottles collected in recycling bag",
            "improvement_score": 86,
            "cleaning_summary": "Clear removal of plastic waste from the floor.",
            "evidence_quality": "high",
            "recommendation": "approve",
            "reason": "Images match Plastic Collection with strong visible cleanup.",
        },
    )
    r_ok = _submit_pair(client, s_token, plastic_id, (200, 50, 50), (50, 200, 50), desc="Collected plastic bottles")
    assert r_ok.status_code == 201, r_ok.text
    b_ok = r_ok.json()
    assert b_ok["verification_status"] == "Approved"
    assert b_ok["improvement_score"] == 86
    assert b_ok["points_awarded"] == 50

    # A2. Wrong selected activity (floor cleanup submitted under Waste Segregation) -> Rejected (0 pts)
    _mock_groq_json(
        monkeypatch,
        {
            "activity_match": False,
            "same_location_visual_match": True,
            "detected_activity": "Plastic Collection",
            "before_condition": "Wrapper on floor",
            "after_condition": "Clean floor, no segregation bins shown",
            "improvement_score": 70,
            "cleaning_summary": "Floor cleaned but no waste sorting into categories.",
            "evidence_quality": "medium",
            "recommendation": "reject",
            "reason": "No waste segregation bins or separated waste piles shown.",
        },
    )
    r_wrong = _submit_pair(client, s_token, segregation_id, (210, 60, 60), (60, 210, 60), desc="Picked wrapper from floor")
    assert r_wrong.status_code == 201
    b_wrong = r_wrong.json()
    assert b_wrong["verification_status"] == "Rejected"
    assert b_wrong["points_awarded"] == 0
    assert "Plastic Collection" in b_wrong["rejection_reason"]

    # A3. High score alone with poor/low evidence_quality -> Rejected (0 pts)
    _mock_groq_json(
        monkeypatch,
        {
            "activity_match": True,
            "same_location_visual_match": True,
            "detected_activity": "Plastic Collection",
            "before_condition": "Blurry floor",
            "after_condition": "Blurry floor",
            "improvement_score": 90,
            "cleaning_summary": "Very low quality image.",
            "evidence_quality": "low",
            "recommendation": "approve",
            "reason": "Low image quality.",
        },
    )
    r_low_q = _submit_pair(client, s_token, plastic_id, (215, 65, 65), (65, 215, 65), desc="Low quality test")
    assert r_low_q.status_code == 201
    assert r_low_q.json()["verification_status"] == "Rejected"
    assert r_low_q.json()["points_awarded"] == 0

    # B1. Worse after condition / no improvement -> Rejected (0 pts)
    _mock_groq_json(
        monkeypatch,
        {
            "activity_match": True,
            "same_location_visual_match": True,
            "detected_activity": "Plastic Collection",
            "before_condition": "Clean walkway",
            "after_condition": "More litter visible than before",
            "improvement_score": 10,
            "cleaning_summary": "Area became dirtier.",
            "evidence_quality": "high",
            "recommendation": "reject",
            "reason": "No positive cleaning improvement detected.",
        },
    )
    r_worse = _submit_pair(client, s_token, plastic_id, (220, 70, 70), (70, 220, 70), desc="Worse after test")
    assert r_worse.status_code == 201
    assert r_worse.json()["verification_status"] == "Rejected"
    assert r_worse.json()["points_awarded"] == 0

    # B2. Different visual locations -> Rejected (0 pts)
    _mock_groq_json(
        monkeypatch,
        {
            "activity_match": True,
            "same_location_visual_match": False,
            "detected_activity": "Plastic Collection",
            "before_condition": "Indoor tiled floor",
            "after_condition": "Outdoor garden lawn",
            "improvement_score": 75,
            "cleaning_summary": "Different places.",
            "evidence_quality": "medium",
            "recommendation": "reject",
            "reason": "Before and after photos show completely different locations.",
        },
    )
    r_diff = _submit_pair(client, s_token, plastic_id, (225, 75, 75), (75, 225, 75), desc="Different location test")
    assert r_diff.status_code == 201
    assert r_diff.json()["verification_status"] == "Rejected"
    assert r_diff.json()["points_awarded"] == 0

    # C. Non-cleaning activity (Tree Plantation) uses activity_score & does NOT set cleanliness_improvement_score
    _mock_groq_json(
        monkeypatch,
        {
            "activity_match": True,
            "same_location_visual_match": True,
            "detected_activity": "Tree Plantation",
            "before_condition": "Prepared planting pit in campus soil",
            "after_condition": "Native sapling firmly planted and watered in the same pit",
            "activity_score": 92,
            "activity_summary": "Verified planting of a new sapling.",
            "evidence_quality": "high",
            "recommendation": "approve",
            "reason": "Both images clearly show planting a sapling at the same spot.",
        },
    )
    r_tree = _submit_pair(client, s_token, tree_id, (90, 60, 30), (30, 140, 50), desc="Planted a native neem sapling")
    assert r_tree.status_code == 201, r_tree.text
    b_tree = r_tree.json()
    assert b_tree["verification_status"] == "Approved"
    assert b_tree["cleanliness_improvement_score"] is None
    assert b_tree["activity_verification_score"] == 92
    assert b_tree["points_awarded"] == 100

    # Total points for Student 1 = 50 + 100 = 150
    me = client.get("/api/students/me", headers=h_s).json()
    assert me["total_points"] == 150
    assert me["completed_activities"] == 2


def test_error_handling_retry_idempotency_and_admin_high_point_leaderboard(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
):
    admin_token, _ = _create_college_and_login(client, code="ERR-C", admin_email="err@college.edu")
    s1_token, s1 = _create_student_and_login(client, admin_token, suffix="1")
    s2_token, s2 = _create_student_and_login(client, admin_token, suffix="2")
    h_admin = {"Authorization": f"Bearer {admin_token}"}
    h_s1 = {"Authorization": f"Bearer {s1_token}"}
    h_s2 = {"Authorization": f"Bearer {s2_token}"}

    activities = {a["slug"]: a for a in client.get("/api/activities").json()}
    clean_id = activities["campus-cleanliness"]["id"]  # 75 pts
    plastic_id = activities["plastic-collection"]["id"]  # 50 pts

    # 1. Groq timeout -> Pending Retry, 0 pts
    class TimeoutClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, *args, **kwargs):
            raise httpx.TimeoutException("Timed out")

    monkeypatch.setattr("app.services.ai_verification_service.httpx.Client", TimeoutClient)
    r_timeout = _submit_pair(client, s1_token, clean_id, (101, 102, 103), (104, 105, 106), desc="Timeout test")
    assert r_timeout.status_code == 201
    assert r_timeout.json()["verification_status"] == "Pending Retry"
    assert r_timeout.json()["points_awarded"] == 0
    sub_id = r_timeout.json()["id"]

    # 2. Groq invalid JSON -> Pending Retry, 0 pts
    _mock_groq_json(monkeypatch, "{not valid json!!!")
    r_bad_json = client.post(f"/api/submissions/{sub_id}/retry", headers=h_s1)
    assert r_bad_json.status_code == 200
    assert r_bad_json.json()["verification_status"] == "Pending Retry"
    assert r_bad_json.json()["points_awarded"] == 0

    # 3. Groq 429 rate limit -> Pending Retry, 0 pts
    _mock_groq_json(monkeypatch, {}, status_code=429)
    r_rate = client.post(f"/api/submissions/{sub_id}/retry", headers=h_s1)
    assert r_rate.status_code == 200
    assert r_rate.json()["verification_status"] == "Pending Retry"

    # 4. Retry succeeds -> Approved (+75 pts), repeated retry does NOT duplicate points
    _mock_groq_json(
        monkeypatch,
        {
            "activity_match": True,
            "same_location_visual_match": True,
            "detected_activity": "Campus Cleanliness",
            "before_condition": "Littered campus corridor",
            "after_condition": "Clean corridor",
            "improvement_score": 85,
            "cleaning_summary": "Cleaned corridor.",
            "evidence_quality": "high",
            "recommendation": "approve",
            "reason": "Visible cleanup.",
        },
    )
    r_pass = client.post(f"/api/submissions/{sub_id}/retry", headers=h_s1)
    assert r_pass.status_code == 200
    assert r_pass.json()["verification_status"] == "Approved"
    assert r_pass.json()["points_awarded"] == 75

    r_pass_again = client.post(f"/api/submissions/{sub_id}/retry", headers=h_s1)
    assert r_pass_again.status_code == 200
    assert client.get("/api/students/me", headers=h_s1).json()["total_points"] == 75

    # Student 2 earns 50 pts -> Student 1 (75 pts) ranks #1, Student 2 (50 pts) ranks #2
    _mock_groq_json(
        monkeypatch,
        {
            "activity_match": True,
            "same_location_visual_match": True,
            "detected_activity": "Plastic Collection",
            "before_condition": "Plastic bottles on path",
            "after_condition": "Path cleared",
            "improvement_score": 80,
            "cleaning_summary": "Collected plastic.",
            "evidence_quality": "good",
            "recommendation": "approve",
            "reason": "Clean plastic removal.",
        },
    )
    r_s2 = _submit_pair(client, s2_token, plastic_id, (111, 112, 113), (114, 115, 116), desc="S2 plastic")
    assert r_s2.status_code == 201
    assert r_s2.json()["points_awarded"] == 50

    # Student privacy isolation
    assert client.get(f"/api/submissions/{sub_id}", headers=h_s2).status_code == 403

    # Admin Leaderboard & Admin Submissions High-Point-Wise order
    admin_lb = client.get("/api/college/leaderboard", headers=h_admin).json()
    assert admin_lb["entries"][0]["full_name"] == "Student 1"
    assert admin_lb["entries"][0]["total_points"] == 75
    assert admin_lb["entries"][1]["full_name"] == "Student 2"
    assert admin_lb["entries"][1]["total_points"] == 50

    admin_subs = client.get("/api/college/submissions?sort_by=highest_points", headers=h_admin).json()
    assert admin_subs[0]["student_name"] == "Student 1"
    assert admin_subs[0]["student_total_points"] == 75
    assert admin_subs[1]["student_name"] == "Student 2"
    assert admin_subs[1]["student_total_points"] == 50

    # Centralized DB GridFS media URLs work across all devices & cross-origin headers exist
    before_media_url = r_s2.json()["before_image_url"]
    after_media_url = r_s2.json()["after_image_url"]
    assert before_media_url.startswith("/api/media/")
    assert after_media_url.startswith("/api/media/")
    m_before = client.get(before_media_url)
    m_after = client.get(after_media_url)
    assert m_before.status_code == 200 and len(m_before.content) > 0
    assert m_after.status_code == 200 and len(m_after.content) > 0
    assert m_before.headers.get("cross-origin-resource-policy") == "cross-origin"

    # Missing legacy /uploads/submissions/*.jpg URLs are suppressed cleanly (no broken 404 image URLs)
    from bson import ObjectId  # noqa: E402
    db = app.dependency_overrides[get_db]()
    db.submissions.update_one(
        {"_id": ObjectId(r_s2.json()["id"])},
        {"$set": {"before_file_id": None, "before_image_url": "/uploads/submissions/missing_legacy.jpg"}},
    )
    missing_check = client.get(f"/api/submissions/{r_s2.json()['id']}", headers={"Authorization": f"Bearer {s2_token}"})
    assert missing_check.status_code == 200
    assert missing_check.json()["before_image_url"] == ""

    # 5. MongoDB unavailability handled gracefully with 503
    app.dependency_overrides.pop(get_db, None)
    monkeypatch.setattr(mongo_manager, "connected", False)
    monkeypatch.setattr(mongo_manager, "db", None)
    monkeypatch.setattr(mongo_manager, "connect", lambda: False)
    mongo_manager.connection_error = "Simulated Atlas outage"
    with pytest.raises(HTTPException) as exc_info:
        get_db()
    assert exc_info.value.status_code == 503


def test_exclusive_10m_lock_and_30_min_window(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
):
    admin_token, _ = _create_college_and_login(client, code="LOCK-C", admin_email="lock@college.edu")
    s1_token, _ = _create_student_and_login(client, admin_token, suffix="11")
    s2_token, _ = _create_student_and_login(client, admin_token, suffix="12")
    h_s1 = {"Authorization": f"Bearer {s1_token}"}
    h_s2 = {"Authorization": f"Bearer {s2_token}"}

    acts = client.get("/api/activities").json()
    act_id = acts[0]["id"]

    # 1. Student 1 acquires a 10m Before lock
    lock_res = client.post(
        "/api/location-locks/before",
        headers=h_s1,
        json={"latitude": 12.9716, "longitude": 77.5946, "activity_id": act_id},
    )
    assert lock_res.status_code == 201, lock_res.text
    lock_data = lock_res.json()
    assert lock_data["radius_meters"] == 10.0
    assert lock_data["window_minutes"] == 30
    assert lock_data["remaining_seconds"] > 1700

    # 2. Student 2 cannot reserve or submit within 10m of Student 1's active spot
    peer_conflict = client.post(
        "/api/location-locks/before",
        headers=h_s2,
        json={"latitude": 12.97164, "longitude": 77.59463, "activity_id": act_id},
    )
    assert peer_conflict.status_code == 409
    assert "frozen by another student" in peer_conflict.json()["detail"]

    direct_sub_conflict = _submit_pair(
        client,
        s2_token,
        act_id,
        (201, 202, 203),
        (204, 205, 206),
        b_lat="12.97163",
        b_lon="77.59462",
        a_lat="12.97164",
        a_lon="77.59463",
    )
    assert direct_sub_conflict.status_code == 409

    # 3. Student 2 CAN inspect peer spots and reserve a spot > 10m away (~22m)
    active_s2 = client.get("/api/location-locks/active", headers=h_s2)
    assert active_s2.status_code == 200
    assert len(active_s2.json()["frozen_peer_spots"]) == 1

    far_lock = client.post(
        "/api/location-locks/before",
        headers=h_s2,
        json={"latitude": 12.97182, "longitude": 77.59460, "activity_id": act_id},
    )
    assert far_lock.status_code == 201
    assert client.delete("/api/location-locks/me", headers=h_s2).json()["released"] == 1

    # 4. 30-minute validity window enforced strictly on backend
    now = datetime.now(timezone.utc)
    expired_gps = verify_gps_captures(
        college_lat=12.9716,
        college_lon=77.5946,
        allowed_radius_meters=300.0,
        before_lat=12.9716,
        before_lon=77.5946,
        before_accuracy=15.0,
        before_timestamp=now,
        after_lat=12.97165,
        after_lon=77.59465,
        after_accuracy=15.0,
        after_timestamp=now + timedelta(minutes=31),
    )
    assert expired_gps.passed is False
    assert "30-minute validity window" in expired_gps.reason

    # 5. Once Student 1 submits, their lock auto-releases and Student 2 can use that spot
    _mock_groq_json(
        monkeypatch,
        {
            "activity_match": True,
            "same_location_visual_match": True,
            "detected_activity": "Campus Cleanliness",
            "before_condition": "Litter",
            "after_condition": "Clean",
            "improvement_score": 88,
            "cleaning_summary": "Cleared litter cleanly.",
            "evidence_quality": "good",
            "recommendation": "approve",
            "reason": "Clean campus improvement.",
        },
    )
    s1_sub = _submit_pair(client, s1_token, act_id, (211, 212, 213), (214, 215, 216))
    assert s1_sub.status_code == 201
    assert s1_sub.json()["verification_status"] == "Approved"

    assert client.get("/api/location-locks/active", headers=h_s1).json()["my_lock"] is None
    now_free = client.post(
        "/api/location-locks/before",
        headers=h_s2,
        json={"latitude": 12.9716, "longitude": 77.5946, "activity_id": act_id},
    )
    assert now_free.status_code == 201


def test_yolo_detection_annotation_and_groq_context(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
):
    from app.services.yolo_detection_service import detect_and_annotate_pair  # noqa: E402

    img_dir = BACKEND_DIR.parent / "frontend" / "public" / "images" / "activities"
    before_bytes = (img_dir / "campus-cleanliness.png").read_bytes()
    after_bytes = (img_dir / "waste-segregation.png").read_bytes()

    yolo_res = detect_and_annotate_pair(
        before_bytes=before_bytes,
        after_bytes=after_bytes,
        activity={"activity_name": "Campus Cleanliness", "activity_type": "cleaning"},
    )
    assert yolo_res.success is True
    assert yolo_res.model_name == "yolo-world-s.onnx"
    assert len(yolo_res.before_detections) > 0
    assert "label" in yolo_res.before_detections[0]
    assert "confidence" in yolo_res.before_detections[0]
    assert len(yolo_res.before_detections[0]["bbox"]) == 4
    assert yolo_res.before_annotated_bytes and len(yolo_res.before_annotated_bytes) > 1000
    assert yolo_res.after_annotated_bytes and len(yolo_res.after_annotated_bytes) > 1000

    # End-to-end API submission: verify YOLO detections are injected into Groq prompt and annotated images are stored in DB
    captured_prompts: list[str] = []

    class CaptureGroqResp:
        status_code = 200

        def json(self):
            return {
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "activity_match": True,
                                    "same_location_visual_match": True,
                                    "detected_activity": "Campus Cleanliness",
                                    "before_condition": "People collecting litter with bags",
                                    "after_condition": "Sorted waste bins cleanly maintained",
                                    "improvement_score": 84,
                                    "cleaning_summary": "Clear cleanup improvement confirmed.",
                                    "evidence_quality": "good",
                                    "recommendation": "approve",
                                    "reason": "Visible cleanup supported by YOLO and scene audit.",
                                }
                            )
                        }
                    }
                ]
            }

    class CaptureGroqClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, *args, **kwargs):
            msgs = kwargs["json"]["messages"]
            user_text = msgs[1]["content"][0]["text"]
            captured_prompts.append(user_text)
            return CaptureGroqResp()

    monkeypatch.setattr("app.services.ai_verification_service.httpx.Client", CaptureGroqClient)

    admin_token, _ = _create_college_and_login(client, code="YOLO-C", admin_email="yolo@college.edu")
    s_token, _ = _create_student_and_login(client, admin_token, suffix="99")
    acts = client.get("/api/activities").json()
    cleaning_id = next(a["id"] for a in acts if a["slug"] == "campus-cleanliness")

    now = datetime.now(timezone.utc)
    sub_res = client.post(
        "/api/submissions",
        headers={"Authorization": f"Bearer {s_token}"},
        data={
            "activity_id": cleaning_id,
            "description": "YOLO verified campus cleanup",
            "before_latitude": "12.9716",
            "before_longitude": "77.5946",
            "before_accuracy": "12",
            "before_timestamp": now.isoformat(),
            "after_latitude": "12.97165",
            "after_longitude": "77.59465",
            "after_accuracy": "12",
            "after_timestamp": (now + timedelta(minutes=5)).isoformat(),
        },
        files={
            "before_image": ("before.png", before_bytes, "image/png"),
            "after_image": ("after.png", after_bytes, "image/png"),
        },
    )
    assert sub_res.status_code == 201, sub_res.text
    body = sub_res.json()
    assert body["verification_status"] == "Approved"
    assert body["yolo_model"] == "yolo-world-s.onnx"
    assert body["before_annotated_image_url"].startswith("/api/media/")
    assert body["after_annotated_image_url"].startswith("/api/media/")
    assert body["yolo_detection_result"]["success"] is True
    assert any(c["key"] == "yolo_detection" for c in body["verification_checks"])

    # Verify Groq prompt actually received YOLO detection metadata & comparison
    assert len(captured_prompts) == 1
    assert "YOLO Model: yolo-world-s.onnx" in captured_prompts[0]
    assert "YOLO BEFORE Detections:" in captured_prompts[0]

    # Verify annotated images are readable from GridFS via /api/media/...
    ann_b = client.get(body["before_annotated_image_url"])
    ann_a = client.get(body["after_annotated_image_url"])
    assert ann_b.status_code == 200 and ann_b.headers["content-type"] == "image/jpeg"
    assert ann_a.status_code == 200 and ann_a.headers["content-type"] == "image/jpeg"

    # Partial cleanup should never blindly award full 75/75 points when remaining_items exist
    _mock_groq_json(
        monkeypatch,
        {
            "activity_match": True,
            "same_location_visual_match": True,
            "detected_activity": "Campus Cleanliness",
            "before_condition": "Several bottles and wrappers on grass",
            "after_condition": "Large bag cleared but 2 wrappers remain near left border",
            "cleaning_completion_percent": 68,
            "cleaned_items": ["Large garbage bag removed", "2 bottles collected"],
            "remaining_items": ["2 plastic wrappers remain on left lawn"],
            "improvement_score": 88,
            "cleaning_summary": "Partial cleanup verified; remaining litter keeps score proportional.",
            "evidence_quality": "good",
            "recommendation": "approve",
            "reason": "Partial cleanup completed; some wrappers still remain.",
        },
    )
    s2_token, _ = _create_student_and_login(client, admin_token, suffix="98")
    partial_res = _submit_pair(client, s2_token, cleaning_id, (221, 222, 223), (224, 225, 226), desc="Partial cleanup")
    assert partial_res.status_code == 201, partial_res.text
    p_body = partial_res.json()
    assert p_body["verification_status"] == "Approved"
    assert p_body["improvement_score"] == 68
    assert p_body["ai_verification_result"]["grade"] == "C"
    assert len(p_body["ai_verification_result"]["cleaned_items"]) == 2
    assert len(p_body["ai_verification_result"]["remaining_items"]) == 1
    assert p_body["points_awarded"] == 51  # round(75 * 0.68) instead of blind full 75 pts!

    # Student cannot delete via admin endpoint (403); College B admin cannot delete College A submission (403)
    assert client.delete(f"/api/college/submissions/{p_body['id']}", headers={"Authorization": f"Bearer {s2_token}"}).status_code == 403
    other_admin, _ = _create_college_and_login(client, code="YOLO-OTHER", admin_email="other@college.edu")
    assert client.delete(f"/api/college/submissions/{p_body['id']}", headers={"Authorization": f"Bearer {other_admin}"}).status_code == 403

    # College A Admin removes student's activity -> submission + GridFS media deleted & 51 pts deducted cleanly
    del_res = client.delete(
        f"/api/college/submissions/{p_body['id']}",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert del_res.status_code == 200, del_res.text
    del_body = del_res.json()
    assert del_body["deleted"] is True
    assert del_body["points_revoked"] == 51
    assert del_body["student_total_points"] == 0
    assert del_body["student_completed_activities"] == 0

    assert client.get(f"/api/college/submissions/{p_body['id']}", headers={"Authorization": f"Bearer {admin_token}"}).status_code == 404
    assert client.get(p_body["before_image_url"]).status_code == 404
    assert client.get(p_body["before_annotated_image_url"]).status_code == 404


def test_college_location_update_propagates_to_dashboard_and_student_me(client: TestClient):
    admin_token, _ = _create_college_and_login(
        client,
        code="LOC-SYNC-01",
        admin_email="locadmin@college.edu",
        lat=12.9716,
        lon=77.5946,
    )
    student_token, _ = _create_student_and_login(client, admin_token, suffix="LOC01")

    upd = client.put(
        "/api/colleges/me/location",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "latitude": 11.016844,
            "longitude": 76.955832,
            "allowed_radius_meters": 400,
            "max_gps_accuracy_meters": 150,
            "address": "Kuniyamuthur Main Campus, Coimbatore",
            "city": "Coimbatore",
            "state": "Tamil Nadu",
        },
    )
    assert upd.status_code == 200, upd.text
    upd_body = upd.json()
    assert upd_body["latitude"] == pytest.approx(11.016844, abs=1e-6)
    assert upd_body["longitude"] == pytest.approx(76.955832, abs=1e-6)
    assert upd_body["city"] == "Coimbatore"
    assert upd_body["state"] == "Tamil Nadu"
    assert upd_body["allowed_radius_meters"] == 400

    dash = client.get("/api/college/dashboard", headers={"Authorization": f"Bearer {admin_token}"})
    assert dash.status_code == 200, dash.text
    dash_college = dash.json()["college"]
    assert dash_college["latitude"] == pytest.approx(11.016844, abs=1e-6)
    assert dash_college["longitude"] == pytest.approx(76.955832, abs=1e-6)
    assert dash_college["address"] == "Kuniyamuthur Main Campus, Coimbatore"
    assert dash_college["city"] == "Coimbatore"
    assert dash_college["state"] == "Tamil Nadu"

    me_res = client.get("/api/auth/me", headers={"Authorization": f"Bearer {student_token}"})
    assert me_res.status_code == 200, me_res.text
    c_loc = me_res.json()["student"]["college_location"]
    assert c_loc["latitude"] == pytest.approx(11.016844, abs=1e-6)
    assert c_loc["longitude"] == pytest.approx(76.955832, abs=1e-6)
    assert c_loc["city"] == "Coimbatore"
    assert c_loc["state"] == "Tamil Nadu"

    # College can raise max_gps_accuracy_meters up to 1000m for indoor/Wi-Fi devices
    acc_upd = client.put(
        "/api/colleges/me/location",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "latitude": 11.016844,
            "longitude": 76.955832,
            "allowed_radius_meters": 500,
            "max_gps_accuracy_meters": 300,
        },
    )
    assert acc_upd.status_code == 200, acc_upd.text
    assert acc_upd.json()["max_gps_accuracy_meters"] == 300.0

    # Same-location jitter check: ~85m drift with 90m & 180m indoor accuracies passes under 300m accuracy limit
    now = datetime.now(timezone.utc)
    indoor_jitter_ok = verify_gps_captures(
        college_lat=11.016844,
        college_lon=76.955832,
        allowed_radius_meters=500.0,
        before_lat=11.016844,
        before_lon=76.955832,
        before_accuracy=90.0,
        before_timestamp=now,
        after_lat=11.017600,
        after_lon=76.955832,
        after_accuracy=180.0,
        after_timestamp=now + timedelta(minutes=3),
        max_accuracy_meters=300.0,
    )
    assert indoor_jitter_ok.passed is True
    assert indoor_jitter_ok.same_location_max_meters == 185.0

    # True 300m separation still fails even with coarse accuracies (capped at 250m max)
    too_far_apart = verify_gps_captures(
        college_lat=11.016844,
        college_lon=76.955832,
        allowed_radius_meters=500.0,
        before_lat=11.016844,
        before_lon=76.955832,
        before_accuracy=180.0,
        before_timestamp=now,
        after_lat=11.019550,
        after_lon=76.955832,
        after_accuracy=180.0,
        after_timestamp=now + timedelta(minutes=3),
        max_accuracy_meters=300.0,
    )
    assert too_far_apart.passed is False
    assert "same-location limit" in too_far_apart.reason


def test_student_and_admin_avatar_upload_and_leaderboard_sync(client: TestClient):
    admin_token, admin_col = _create_college_and_login(
        client,
        code="AVATAR-01",
        admin_email="avataradmin@college.edu",
        lat=11.0168,
        lon=76.9558,
    )
    assert admin_col["avatar_url"] == ""
    student_token, student_obj = _create_student_and_login(client, admin_token, suffix="AV1")
    assert student_obj["avatar_url"] == ""

    # Admin uploads profile photo -> persisted in GridFS and visible on /api/auth/me
    admin_avatar_bytes = _make_png((20, 120, 60), size=(120, 120))
    adm_res = client.post(
        "/api/colleges/me/avatar",
        headers={"Authorization": f"Bearer {admin_token}"},
        files={"avatar": ("admin.png", admin_avatar_bytes, "image/png")},
    )
    assert adm_res.status_code == 200, adm_res.text
    admin_url = adm_res.json()["avatar_url"]
    assert admin_url.startswith("/api/media/")
    assert client.get(admin_url).status_code == 200
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {admin_token}"}).json()["college"]["avatar_url"] == admin_url

    # Student uploads profile photo -> persisted in GridFS and reflected in /api/leaderboard & /api/college/leaderboard
    stu_avatar_bytes = _make_png((50, 160, 90), size=(120, 120))
    stu_res = client.post(
        "/api/students/me/avatar",
        headers={"Authorization": f"Bearer {student_token}"},
        files={"avatar": ("student.png", stu_avatar_bytes, "image/png")},
    )
    assert stu_res.status_code == 200, stu_res.text
    stu_url = stu_res.json()["avatar_url"]
    assert stu_url.startswith("/api/media/")
    assert client.get(stu_url).status_code == 200

    lb_student = client.get("/api/leaderboard", headers={"Authorization": f"Bearer {student_token}"}).json()
    assert lb_student["entries"][0]["avatar_url"] == stu_url

    lb_admin = client.get("/api/college/leaderboard", headers={"Authorization": f"Bearer {admin_token}"}).json()
    assert lb_admin["entries"][0]["avatar_url"] == stu_url
