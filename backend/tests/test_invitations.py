from __future__ import annotations

from datetime import datetime, timedelta, timezone
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import mongomock
import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings  # noqa: E402
from app.database.mongodb import get_db, mongo_manager  # noqa: E402
from app.database.seed import seed_reference_data  # noqa: E402
from app.main import app  # noqa: E402
from app.services.invitation_service import hash_invitation_token  # noqa: E402


@pytest.fixture()
def invite_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    mock_client = mongomock.MongoClient()
    db = mock_client["green_education_invite_test"]
    seed_reference_data(db)

    monkeypatch.setenv("MONGODB_URL", "")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-for-pytest-invite-suite-123456")
    monkeypatch.setenv("ADMIN_SETUP_KEY", "setup-secret-key-123")
    monkeypatch.setenv("FRONTEND_URL", "http://localhost:5173")
    monkeypatch.setenv("INVITATION_TOKEN_EXPIRE_HOURS", "1")
    monkeypatch.setenv("SMTP_HOST", "smtp.gmail.com")
    monkeypatch.setenv("SMTP_PORT", "587")
    monkeypatch.setenv("SMTP_USERNAME", "admin@skcet.ac.in")
    monkeypatch.setenv("SMTP_PASSWORD", "test-app-pw")
    monkeypatch.setenv("SMTP_FROM_EMAIL", "admin@skcet.ac.in")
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


def _setup_college_admin(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/colleges",
        headers={"X-Setup-Key": "setup-secret-key-123"},
        json={
            "college_name": "SKCET Green Campus",
            "college_code": "SKCET-01",
            "college_email": "info@skcet.ac.in",
            "admin_name": "Admin SKCET",
            "admin_email": "admin@skcet.ac.in",
            "password": "AdminPassword123!",
            "address": "Kuniyamuthur, Coimbatore",
            "city": "Coimbatore",
            "state": "Tamil Nadu",
            "latitude": 10.9388,
            "longitude": 76.9522,
            "allowed_radius_meters": 300.0,
        },
    )
    assert res.status_code == 201, res.text
    login_res = client.post(
        "/api/auth/college/login",
        json={"email": "admin@skcet.ac.in", "password": "AdminPassword123!"},
    )
    assert login_res.status_code == 200
    return {"Authorization": f"Bearer {login_res.json()['access_token']}"}


def _extract_token(url: str) -> str:
    parsed = urlparse(url)
    return parse_qs(parsed.query)["token"][0]


def test_student_email_invitation_full_lifecycle(invite_env, monkeypatch: pytest.MonkeyPatch):
    client, db = invite_env
    admin_headers = _setup_college_admin(client)

    sent_emails: list[dict] = []
    should_fail = {"flag": True}

    def fake_send_email(*, to_email: str, student_name: str, activation_url: str):
        sent_emails.append({"to": to_email, "name": student_name, "url": activation_url})
        if should_fail["flag"]:
            return False, "Simulated SMTP timeout error"
        return True, None

    monkeypatch.setattr(
        "app.services.invitation_service.send_student_invitation_email",
        fake_send_email,
    )

    # Unauthenticated invite rejected
    unauth = client.post("/api/admin/students/invite", json={})
    assert unauth.status_code in (401, 403)

    invite_payload = {
        "full_name": "Rhythan S",
        "student_id": "SKCET-727724EUCS212",
        "email": "srhythan2006@gmail.com",
        "institution_type": "College",
        "department_or_class": "Computer Science",
        "year_or_class": "2nd Year",
        "city": "Coimbatore",
        "state": "Tamil Nadu",
    }

    # 1. Initial invite where SMTP fails -> pending student preserved with Failed status
    fail_res = client.post("/api/admin/students/invite", headers=admin_headers, json=invite_payload)
    assert fail_res.status_code == 201, fail_res.text
    fail_body = fail_res.json()
    assert fail_body["email_sent"] is False
    assert fail_body["invitation"]["invitation_status"] == "Failed"
    assert fail_body["student"]["account_status"] == "pending"
    student_record_id = fail_body["student"]["id"]
    first_token = _extract_token(sent_emails[0]["url"])

    # Verify raw token is NEVER stored in MongoDB and expiry is exactly 1 hour
    stored_doc = db.students.find_one({"email": "srhythan2006@gmail.com"})
    assert stored_doc is not None
    assert stored_doc["invitation_token_hash"] == hash_invitation_token(first_token)
    assert first_token not in str(stored_doc)
    expiry_delta = stored_doc["invitation_expires_at"] - stored_doc["invitation_created_at"]
    assert abs(expiry_delta.total_seconds() - 3600) <= 2

    # Pending account cannot access protected student dashboard APIs
    from app.utils.security import ROLE_STUDENT, create_access_token
    pending_jwt = create_access_token(
        subject=str(stored_doc["_id"]),
        role=ROLE_STUDENT,
        college_id=str(stored_doc["college_id"]),
    )
    dash_pending = client.get("/api/dashboard/me", headers={"Authorization": f"Bearer {pending_jwt}"})
    assert dash_pending.status_code == 403

    # Duplicate email / student ID rejected
    dup_res = client.post("/api/admin/students/invite", headers=admin_headers, json=invite_payload)
    assert dup_res.status_code == 409

    # Pending account cannot log in before activation
    pending_login = client.post(
        "/api/auth/student/login",
        json={"email": "srhythan2006@gmail.com", "password": "AnyPassword123"},
    )
    assert pending_login.status_code == 403

    # 2. Resend invitation with working SMTP -> invalidates first token, issues fresh token
    should_fail["flag"] = False
    resend_res = client.post(
        f"/api/admin/students/{student_record_id}/resend-invitation",
        headers=admin_headers,
    )
    assert resend_res.status_code == 200, resend_res.text
    resend_body = resend_res.json()
    assert resend_body["email_sent"] is True
    assert resend_body["smtp_accepted"] is True
    assert resend_body["invitation"]["invitation_status"] == "Sent"
    assert resend_body["invitation"]["invitation_attempt_count"] == 2
    assert db.students.count_documents({"email": "srhythan2006@gmail.com"}) == 1

    second_token = _extract_token(sent_emails[1]["url"])
    assert second_token != first_token
    assert sent_emails[1]["url"].startswith(
        "http://localhost:5173/activate-account?token="
    )
    assert "vercel.app" not in sent_emails[1]["url"]

    # Earlier token is invalidated immediately
    old_val = client.get("/api/auth/validate-invitation", params={"token": first_token})
    assert old_val.status_code == 200
    assert old_val.json()["valid"] is False

    # Fresh token validates cleanly
    val_res = client.get("/api/auth/validate-invitation", params={"token": second_token})
    assert val_res.status_code == 200
    val_data = val_res.json()
    assert val_data["valid"] is True
    assert val_data["status"] == "valid"
    assert val_data["full_name"] == "Rhythan S"

    # Admin invitation list shows Sent
    inv_list = client.get("/api/admin/students/invitations", headers=admin_headers)
    assert inv_list.status_code == 200
    assert inv_list.json()[0]["invitation_status"] == "Sent"

    # Mismatched passwords rejected
    mismatch = client.post(
        "/api/auth/activate-account",
        json={
            "token": second_token,
            "password": "GreenUser123",
            "confirm_password": "DifferentPassword123",
        },
    )
    assert mismatch.status_code == 422

    # 3. Activate student account with valid password
    act_res = client.post(
        "/api/auth/activate-account",
        json={
            "token": second_token,
            "password": "GreenUser123",
            "confirm_password": "GreenUser123",
        },
    )
    assert act_res.status_code == 200, act_res.text
    assert act_res.json()["activated"] is True

    # Single-use token cannot be reused
    reuse_val = client.get("/api/auth/validate-invitation", params={"token": second_token})
    assert reuse_val.json()["valid"] is False
    reuse_act = client.post(
        "/api/auth/activate-account",
        json={
            "token": second_token,
            "password": "GreenUser123",
            "confirm_password": "GreenUser123",
        },
    )
    assert reuse_act.status_code == 400

    # Cannot resend invitation to already-activated student
    resend_active = client.post(
        f"/api/admin/students/{student_record_id}/resend-invitation",
        headers=admin_headers,
    )
    assert resend_active.status_code == 409

    # 4. Student can now log in, access Dashboard, and sign in persistently on subsequent logins
    login_res = client.post(
        "/api/auth/student/login",
        json={"email": "srhythan2006@gmail.com", "password": "GreenUser123"},
    )
    assert login_res.status_code == 200, login_res.text
    student_headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}
    me_res = client.get("/api/auth/me", headers=student_headers)
    assert me_res.status_code == 200
    assert me_res.json()["student"]["account_status"] == "active"

    dash_res = client.get("/api/dashboard/me", headers=student_headers)
    assert dash_res.status_code == 200, dash_res.text

    # Re-login again without any invitation token
    login_again = client.post(
        "/api/auth/student/login",
        json={"email": "srhythan2006@gmail.com", "password": "GreenUser123"},
    )
    assert login_again.status_code == 200
    assert client.get(
        "/api/dashboard/me",
        headers={"Authorization": f"Bearer {login_again.json()['access_token']}"},
    ).status_code == 200

    # Student cannot invoke admin invite endpoints
    forbid = client.get("/api/admin/students/invitations", headers=student_headers)
    assert forbid.status_code == 403


def test_expired_invitation_token_rejected(invite_env, monkeypatch: pytest.MonkeyPatch):
    client, db = invite_env
    admin_headers = _setup_college_admin(client)
    captured: list[str] = []

    monkeypatch.setattr(
        "app.services.invitation_service.send_student_invitation_email",
        lambda *, to_email, student_name, activation_url: captured.append(activation_url) or (True, None),
    )

    res = client.post(
        "/api/admin/students/invite",
        headers=admin_headers,
        json={
            "full_name": "Expired Tester",
            "student_id": "SKCET-EXP-01",
            "email": "expired.tester@skcet.ac.in",
            "institution_type": "College",
            "department_or_class": "IT",
            "year_or_class": "1st Year",
            "city": "Coimbatore",
            "state": "Tamil Nadu",
        },
    )
    assert res.status_code == 201
    token = _extract_token(captured[0])

    # Simulate token expiration 1 hour in the past
    db.students.update_one(
        {"email": "expired.tester@skcet.ac.in"},
        {"$set": {"invitation_expires_at": datetime.now(timezone.utc) - timedelta(hours=1)}},
    )

    val = client.get("/api/auth/validate-invitation", params={"token": token})
    assert val.status_code == 200
    assert val.json()["valid"] is False
    assert val.json()["status"] == "expired"

    act = client.post(
        "/api/auth/activate-account",
        json={
            "token": token,
            "password": "GreenUser123",
            "confirm_password": "GreenUser123",
        },
    )
    assert act.status_code == 410
