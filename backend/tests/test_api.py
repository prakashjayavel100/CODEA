from __future__ import annotations

import io
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import mongomock
import pytest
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


def test_gps_haversine_and_geofence_rules():
    now = datetime.now(timezone.utc)
    # ~0 m vs ~25 m away (inside 300m and inside 50m same-location)
    dist_zero = haversine_distance_meters(12.9716, 77.5946, 12.9716, 77.5946)
    assert dist_zero == 0.0

    inside = verify_gps_captures(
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
    assert inside.passed is True
    assert inside.status == "Passed"

    # Outside 300m college geofence (~1.1 km away)
    outside = verify_gps_captures(
        college_lat=12.9716,
        college_lon=77.5946,
        allowed_radius_meters=300.0,
        before_lat=12.9820,
        before_lon=77.5946,
        before_accuracy=10.0,
        before_timestamp=now,
        after_lat=12.9821,
        after_lon=77.5946,
        after_accuracy=10.0,
        after_timestamp=now + timedelta(minutes=3),
    )
    assert outside.passed is False
    assert outside.status == "Failed Verification"
    assert "outside your college's permitted area" in outside.reason

    # Inside 300m geofence, but before & after > 50m apart (~110m apart)
    too_far_apart = verify_gps_captures(
        college_lat=12.9716,
        college_lon=77.5946,
        allowed_radius_meters=300.0,
        before_lat=12.9710,
        before_lon=77.5946,
        before_accuracy=10.0,
        before_timestamp=now,
        after_lat=12.9720,
        after_lon=77.5946,
        after_accuracy=10.0,
        after_timestamp=now + timedelta(minutes=3),
    )
    assert too_far_apart.passed is False
    assert "same-location limit" in too_far_apart.reason


def test_college_admin_student_crud_and_isolation(client: TestClient):
    admin1_token, _ = _create_college_and_login(client, code="COL-A", admin_email="adminA@college.edu")
    admin2_token, _ = _create_college_and_login(client, code="COL-B", admin_email="adminB@college.edu")

    s1_token, s1 = _create_student_and_login(client, admin1_token, suffix="1")
    h_admin1 = {"Authorization": f"Bearer {admin1_token}"}
    h_admin2 = {"Authorization": f"Bearer {admin2_token}"}
    h_s1 = {"Authorization": f"Bearer {s1_token}"}

    # Student cannot access college admin endpoints
    assert client.get("/api/college/students", headers=h_s1).status_code == 403
    assert client.get("/api/college/dashboard", headers=h_s1).status_code == 403

    # Admin 2 cannot access or modify Admin 1's student
    assert client.get(f"/api/college/students/{s1['id']}", headers=h_admin2).status_code == 403
    assert (
        client.put(
            f"/api/college/students/{s1['id']}",
            headers=h_admin2,
            json={"city": "HackCity"},
        ).status_code
        == 403
    )

    # Admin 1 can edit, filter, and deactivate student
    upd = client.put(
        f"/api/college/students/{s1['id']}",
        headers=h_admin1,
        json={"department_or_class": "Botany", "year_or_class": "3rd Year"},
    )
    assert upd.status_code == 200
    assert upd.json()["department_or_class"] == "Botany"

    listed = client.get("/api/college/students?search=STU-2026-01", headers=h_admin1)
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    # Student safe profile update cannot alter college_id or student_id
    prof_upd = client.put(
        "/api/students/me",
        headers=h_s1,
        json={"city": "Mysuru", "student_id": "TAMPERED", "total_points": 9999},
    )
    assert prof_upd.status_code == 200
    assert prof_upd.json()["city"] == "Mysuru"
    assert prof_upd.json()["student_id"] == "STU-2026-01"
    assert prof_upd.json()["total_points"] == 0

    # Deactivate student -> login blocked
    deact = client.delete(f"/api/college/students/{s1['id']}", headers=h_admin1)
    assert deact.status_code == 200
    blocked_login = client.post(
        "/api/auth/student/login",
        json={"email": "student1@college.edu", "password": "StudentPassword123!"},
    )
    assert blocked_login.status_code == 403


def test_gps_camera_groq_ai_automatic_approval_retry_and_isolation(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
):
    admin_token, _ = _create_college_and_login(client, code="GVEC-T", admin_email="admin@gvec.edu")
    s1_token, s1 = _create_student_and_login(client, admin_token, suffix="1")
    s2_token, _ = _create_student_and_login(client, admin_token, suffix="2")

    h_s1 = {"Authorization": f"Bearer {s1_token}"}
    h_s2 = {"Authorization": f"Bearer {s2_token}"}
    h_admin = {"Authorization": f"Bearer {admin_token}"}

    acts = client.get("/api/activities").json()
    assert len(acts) == 8
    cleanliness_id = acts[0]["id"]
    assert acts[0]["activity_name"] == "Campus Cleanliness"

    now = datetime.now(timezone.utc)
    t_before = now.isoformat()
    t_after = (now + timedelta(minutes=8)).isoformat()

    # 1. Invalid image upload rejected
    bad_file = client.post(
        "/api/submissions",
        headers=h_s1,
        data={
            "activity_id": cleanliness_id,
            "description": "Cleaned plastic bottles from campus walkway",
            "before_latitude": "12.9716",
            "before_longitude": "77.5946",
            "before_accuracy": "12",
            "before_timestamp": t_before,
            "after_latitude": "12.9717",
            "after_longitude": "77.5947",
            "after_accuracy": "12",
            "after_timestamp": t_after,
        },
        files={
            "before_image": ("bad.txt", b"not-an-image", "text/plain"),
            "after_image": ("after.png", _make_png((36, 107, 69)), "image/png"),
        },
    )
    assert bad_file.status_code == 400

    # 2. Outside college geofence -> Failed Verification, 0 points
    outside_res = client.post(
        "/api/submissions",
        headers=h_s1,
        data={
            "activity_id": cleanliness_id,
            "description": "Cleaned park outside college radius",
            "before_latitude": "12.9900",
            "before_longitude": "77.5946",
            "before_accuracy": "10",
            "before_timestamp": t_before,
            "after_latitude": "12.9901",
            "after_longitude": "77.5946",
            "after_accuracy": "10",
            "after_timestamp": t_after,
        },
        files={
            "before_image": ("b1.png", _make_png((120, 90, 60)), "image/png"),
            "after_image": ("a1.png", _make_png((40, 110, 60)), "image/png"),
        },
    )
    assert outside_res.status_code == 201, outside_res.text
    assert outside_res.json()["verification_status"] == "Failed Verification"
    assert outside_res.json()["points_awarded"] == 0

    # 3. Groq API fails -> Pending Retry, 0 points
    class FailingResponse:
        status_code = 503
        text = "Service Unavailable"

    class MockClientFail:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, *args, **kwargs):
            return FailingResponse()

    monkeypatch.setattr("app.services.ai_verification_service.httpx.Client", MockClientFail)

    retry_sub_res = client.post(
        "/api/submissions",
        headers=h_s1,
        data={
            "activity_id": cleanliness_id,
            "description": "Cleaned dry leaves and litter along main walkway",
            "before_latitude": "12.9717",
            "before_longitude": "77.5946",
            "before_accuracy": "10",
            "before_timestamp": t_before,
            "after_latitude": "12.9718",
            "after_longitude": "77.5947",
            "after_accuracy": "10",
            "after_timestamp": t_after,
        },
        files={
            "before_image": ("b2.png", _make_png((150, 100, 80)), "image/png"),
            "after_image": ("a2.png", _make_png((50, 130, 80)), "image/png"),
        },
    )
    assert retry_sub_res.status_code == 201, retry_sub_res.text
    sub_body = retry_sub_res.json()
    assert sub_body["verification_status"] == "Pending Retry"
    assert sub_body["points_awarded"] == 0
    assert sub_body["can_retry_ai"] is True
    assert sub_body["before_image_url"].startswith("/api/media/")
    assert sub_body["after_image_url"].startswith("/api/media/")
    assert client.get(sub_body["before_image_url"]).status_code == 200
    assert client.get(sub_body["after_image_url"]).status_code == 200
    sub_id = sub_body["id"]

    # Student 2 cannot view or retry Student 1's submission
    assert client.get(f"/api/submissions/{sub_id}", headers=h_s2).status_code == 403
    assert client.post(f"/api/submissions/{sub_id}/retry", headers=h_s2).status_code == 403

    # 4. Retry with valid Groq Qwen JSON -> Auto Approved, 75 pts awarded exactly once
    class SuccessResponse:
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
                                    "before_condition": "Scattered wrappers and plastic litter on walkway",
                                    "after_condition": "Walkway is clean and free of visible litter",
                                    "cleanliness_improvement_score": 88,
                                    "cleaning_summary": "Significant visible removal of waste along the campus path.",
                                    "evidence_quality": "good",
                                    "recommendation": "approve",
                                    "reason": "Clear before-and-after campus cleanliness improvement.",
                                }
                            )
                        }
                    }
                ]
            }

    class MockClientSuccess:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, *args, **kwargs):
            return SuccessResponse()

    monkeypatch.setattr("app.services.ai_verification_service.httpx.Client", MockClientSuccess)

    retry_ok = client.post(f"/api/submissions/{sub_id}/retry", headers=h_s1)
    assert retry_ok.status_code == 200, retry_ok.text
    approved = retry_ok.json()
    assert approved["verification_status"] == "Approved"
    assert approved["cleanliness_improvement_score"] == 88
    assert approved["points_awarded"] == 75
    assert approved["points_transaction_id"] is not None

    # Second retry must NOT double-award points
    retry_again = client.post(f"/api/submissions/{sub_id}/retry", headers=h_s1)
    assert retry_again.status_code == 200

    # Student stats, badges, leaderboard, history, and college admin monitoring updated
    me_res = client.get("/api/students/me", headers=h_s1).json()
    assert me_res["total_points"] == 75
    assert me_res["completed_activities"] == 1
    assert me_res["badges_earned"] == 1

    badges = client.get("/api/badges/me", headers=h_s1).json()
    assert badges["earned_badges"][0]["badge_name"] == "Green Beginner"

    lb = client.get("/api/leaderboard", headers=h_s1).json()
    assert lb["entries"][0]["full_name"] == "Student 1"
    assert lb["entries"][0]["total_points"] == 75

    admin_subs = client.get("/api/college/submissions", headers=h_admin).json()
    assert len(admin_subs) == 2
    admin_dash = client.get("/api/college/dashboard", headers=h_admin).json()
    assert admin_dash["stats"]["approved_submissions"] == 1
    assert admin_dash["stats"]["rejected_submissions"] == 1
    assert admin_dash["stats"]["total_points_earned"] == 75
