from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta, timezone
import hashlib
import secrets
import threading
import time
from typing import Any, Optional
from urllib.parse import quote

from bson import ObjectId
from fastapi import HTTPException, status
from pymongo import ASCENDING, DESCENDING, ReturnDocument
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.config import get_settings
from app.schemas.invitation import (
    ActivateAccountRequest,
    ActivateAccountResponse,
    StudentInvitationItemResponse,
    StudentInviteActionResponse,
    StudentInviteRequest,
    ValidateInvitationResponse,
)
from app.services.auth_service import _compute_effective_invitation_status, serialize_student
from app.services.email_service import send_student_invitation_email
from app.utils.security import hash_password, parse_object_id

_RATE_LOCK = threading.Lock()
_RATE_BUCKETS: dict[str, list[float]] = defaultdict(list)
_RATE_LIMIT_MAX = 40
_RATE_LIMIT_WINDOW_SEC = 60.0


def enforce_invitation_rate_limit(client_ip: str) -> None:
    """Protect public invitation validation and activation endpoints from brute-force probing."""
    key = client_ip or "unknown"
    now_mono = time.monotonic()
    with _RATE_LOCK:
        recent = [ts for ts in _RATE_BUCKETS[key] if now_mono - ts < _RATE_LIMIT_WINDOW_SEC]
        if len(recent) >= _RATE_LIMIT_MAX:
            _RATE_BUCKETS[key] = recent
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many activation requests. Please wait a minute and try again.",
            )
        recent.append(now_mono)
        _RATE_BUCKETS[key] = recent


def hash_invitation_token(raw_token: str) -> str:
    """Compute SHA-256 hex digest of an invitation token (never store raw tokens in MongoDB)."""
    return hashlib.sha256((raw_token or "").encode("utf-8")).hexdigest()


def generate_invitation_token() -> tuple[str, str]:
    """Return (raw_urlsafe_token, sha256_hash)."""
    raw = secrets.token_urlsafe(48)
    return raw, hash_invitation_token(raw)


def build_activation_url(raw_token: str) -> str:
    settings = get_settings()
    raw_front = (settings.FRONTEND_URL or "http://localhost:5173").split(",")[0].strip().rstrip("/")
    base = raw_front or "http://localhost:5173"
    return f"{base}/activate-account?token={quote(raw_token, safe='')}"


def mask_email(email: str) -> str:
    if "@" not in (email or ""):
        return "***"
    local, domain = email.split("@", 1)
    if len(local) <= 2:
        masked_local = local[0] + "*"
    else:
        masked_local = local[:2] + "*" * min(5, len(local) - 2)
    return f"{masked_local}@{domain}"


def _serialize_invitation_item(db: Database, student: dict[str, Any]) -> StudentInvitationItemResponse:
    college_oid = student.get("college_id")
    college_doc = db.colleges.find_one({"_id": college_oid}, {"college_name": 1}) if isinstance(college_oid, ObjectId) else None
    college_name = college_doc["college_name"] if college_doc else student.get("institution_name", "")
    eff_status = _compute_effective_invitation_status(student) or (
        "Accepted" if student.get("account_status", "active") == "active" else "Pending"
    )
    return StudentInvitationItemResponse(
        student_record_id=str(student["_id"]),
        full_name=student["full_name"],
        student_id=student["student_id"],
        email=student["email"],
        college_id=str(college_oid) if college_oid else "",
        college_name=college_name,
        department_or_class=student.get("department_or_class", ""),
        year_or_class=student.get("year_or_class", ""),
        account_status=student.get("account_status", "active"),
        invitation_status=eff_status,
        invitation_created_at=student.get("invitation_created_at") or student.get("created_at"),
        invitation_sent_at=student.get("invitation_sent_at"),
        invitation_expires_at=student.get("invitation_expires_at"),
        invitation_accepted_at=student.get("invitation_accepted_at"),
        invitation_attempt_count=int(student.get("invitation_attempt_count", 0)),
        invitation_last_error=student.get("invitation_last_error"),
    )


def create_student_and_send_invitation(
    db: Database,
    college: dict[str, Any],
    payload: StudentInviteRequest,
) -> StudentInviteActionResponse:
    """Create a pending student account and email a single-use 24h activation link via Gmail SMTP."""
    if db.students.find_one({"email": payload.email}):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A student with this email address already exists.",
        )
    if db.students.find_one({"student_id": payload.student_id}):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This Student ID / Register Number is already registered.",
        )

    settings = get_settings()
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(hours=int(settings.INVITATION_TOKEN_EXPIRE_HOURS))
    raw_token, token_hash = generate_invitation_token()

    doc = {
        "full_name": payload.full_name,
        "student_id": payload.student_id,
        "email": payload.email,
        "password_hash": "",
        "college_id": college["_id"],
        "institution_name": college["college_name"],
        "institution_type": payload.institution_type,
        "department_or_class": payload.department_or_class,
        "year_or_class": payload.year_or_class,
        "city": payload.city,
        "state": payload.state,
        "avatar_url": payload.avatar_url or "",
        "total_points": 0,
        "quiz_points": 0,
        "completed_activities": 0,
        "completed_quizzes": 0,
        "is_active": True,
        "is_demo": False,
        "account_status": "pending",
        "invitation_status": "Pending",
        "invitation_token_hash": token_hash,
        "invitation_token_used": False,
        "invitation_created_at": now,
        "invitation_sent_at": None,
        "invitation_expires_at": expires_at,
        "invitation_accepted_at": None,
        "invitation_attempt_count": 1,
        "invitation_last_error": None,
        "created_at": now,
        "updated_at": now,
    }

    try:
        res = db.students.insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Student email or Student ID already exists.",
        )

    student_oid = res.inserted_id
    activation_url = build_activation_url(raw_token)
    smtp_ok, smtp_err = send_student_invitation_email(
        to_email=payload.email,
        student_name=payload.full_name,
        activation_url=activation_url,
    )

    if smtp_ok:
        sent_at = datetime.now(timezone.utc)
        db.students.update_one(
            {"_id": student_oid},
            {
                "$set": {
                    "invitation_status": "Sent",
                    "invitation_sent_at": sent_at,
                    "invitation_last_error": None,
                    "updated_at": sent_at,
                }
            },
        )
        msg = f"Student added as pending and invitation accepted by SMTP for {payload.email}."
    else:
        fail_at = datetime.now(timezone.utc)
        db.students.update_one(
            {"_id": student_oid},
            {
                "$set": {
                    "invitation_status": "Failed",
                    "invitation_last_error": smtp_err,
                    "updated_at": fail_at,
                }
            },
        )
        msg = f"Student account saved as pending, but email delivery failed: {smtp_err}"

    updated_student = db.students.find_one({"_id": student_oid})
    return StudentInviteActionResponse(
        student=serialize_student(db, updated_student).model_dump(),
        invitation=_serialize_invitation_item(db, updated_student),
        email_sent=smtp_ok,
        smtp_accepted=smtp_ok,
        message=msg,
        error_detail=None if smtp_ok else smtp_err,
    )


def resend_student_invitation(
    db: Database,
    college: dict[str, Any],
    student_record_id: str,
) -> StudentInviteActionResponse:
    """Generate a fresh single-use invitation token (invalidating prior tokens) and resend via Gmail SMTP."""
    oid = parse_object_id(student_record_id, "student_id")
    student = db.students.find_one({"_id": oid, "college_id": college["_id"]})
    if not student:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student not found in your college.",
        )
    if student.get("account_status", "active") == "active" and student.get("password_hash"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This student account has already been activated.",
        )

    settings = get_settings()
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(hours=int(settings.INVITATION_TOKEN_EXPIRE_HOURS))
    raw_token, token_hash = generate_invitation_token()

    # Overwriting invitation_token_hash immediately invalidates any earlier unused token
    db.students.update_one(
        {"_id": oid},
        {
            "$set": {
                "account_status": "pending",
                "invitation_status": "Pending",
                "invitation_token_hash": token_hash,
                "invitation_token_used": False,
                "invitation_expires_at": expires_at,
                "invitation_last_error": None,
                "updated_at": now,
            },
            "$inc": {"invitation_attempt_count": 1},
        },
    )

    activation_url = build_activation_url(raw_token)
    smtp_ok, smtp_err = send_student_invitation_email(
        to_email=student["email"],
        student_name=student["full_name"],
        activation_url=activation_url,
    )

    if smtp_ok:
        sent_at = datetime.now(timezone.utc)
        db.students.update_one(
            {"_id": oid},
            {
                "$set": {
                    "invitation_status": "Sent",
                    "invitation_sent_at": sent_at,
                    "invitation_last_error": None,
                    "updated_at": sent_at,
                }
            },
        )
        msg = f"Fresh invitation accepted by SMTP for {student['email']}."
    else:
        fail_at = datetime.now(timezone.utc)
        db.students.update_one(
            {"_id": oid},
            {
                "$set": {
                    "invitation_status": "Failed",
                    "invitation_last_error": smtp_err,
                    "updated_at": fail_at,
                }
            },
        )
        msg = f"Failed to resend invitation email: {smtp_err}"

    updated_student = db.students.find_one({"_id": oid})
    return StudentInviteActionResponse(
        student=serialize_student(db, updated_student).model_dump(),
        invitation=_serialize_invitation_item(db, updated_student),
        email_sent=smtp_ok,
        smtp_accepted=smtp_ok,
        message=msg,
        error_detail=None if smtp_ok else smtp_err,
    )


def list_college_invitations(
    db: Database,
    college: dict[str, Any],
) -> list[StudentInvitationItemResponse]:
    docs = list(
        db.students.find({"college_id": college["_id"]}).sort(
            [("created_at", DESCENDING), ("full_name", ASCENDING)]
        )
    )
    return [_serialize_invitation_item(db, doc) for doc in docs]


def validate_invitation_token(db: Database, raw_token: str) -> ValidateInvitationResponse:
    cleaned = (raw_token or "").strip()
    if len(cleaned) < 16:
        return ValidateInvitationResponse(
            valid=False,
            status="invalid",
            message="This invitation link is invalid or malformed.",
        )

    token_hash = hash_invitation_token(cleaned)
    student = db.students.find_one({"invitation_token_hash": token_hash})
    if not student:
        return ValidateInvitationResponse(
            valid=False,
            status="invalid",
            message="This invitation link is invalid, expired, or has already been used.",
        )

    if student.get("account_status") == "active" or student.get("invitation_token_used"):
        return ValidateInvitationResponse(
            valid=False,
            status="used",
            message="This invitation link has already been used to activate your account.",
        )

    expires_at = student.get("invitation_expires_at")
    now = datetime.now(timezone.utc)
    if isinstance(expires_at, datetime):
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if expires_at <= now:
            return ValidateInvitationResponse(
                valid=False,
                status="expired",
                message="This invitation link has expired. Ask your college administrator to resend an invitation.",
            )

    college_doc = (
        db.colleges.find_one({"_id": student.get("college_id")}, {"college_name": 1})
        if student.get("college_id")
        else None
    )
    college_name = college_doc["college_name"] if college_doc else student.get("institution_name", "")

    return ValidateInvitationResponse(
        valid=True,
        status="valid",
        message="Invitation verified. Please set your password to activate your account.",
        full_name=student["full_name"],
        email_masked=mask_email(student["email"]),
        college_name=college_name,
        expires_at=expires_at,
    )


def activate_student_account(
    db: Database,
    payload: ActivateAccountRequest,
) -> ActivateAccountResponse:
    token_hash = hash_invitation_token(payload.token)
    student = db.students.find_one({"invitation_token_hash": token_hash})
    if not student:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or already-used invitation link.",
        )

    if student.get("account_status") == "active" or student.get("invitation_token_used"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This invitation has already been used. Please sign in with your password.",
        )

    expires_at = student.get("invitation_expires_at")
    now = datetime.now(timezone.utc)
    if isinstance(expires_at, datetime):
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if expires_at <= now:
            raise HTTPException(
                status_code=status.HTTP_410_GONE,
                detail="This invitation link has expired. Please request a new invitation from your administrator.",
            )

    hashed_pw = hash_password(payload.password)

    # Atomically activate & consume token hash in one update so single-use is race-safe
    activated_doc = db.students.find_one_and_update(
        {
            "_id": student["_id"],
            "invitation_token_hash": token_hash,
            "invitation_token_used": {"$ne": True},
            "account_status": "pending",
        },
        {
            "$set": {
                "password_hash": hashed_pw,
                "account_status": "active",
                "invitation_status": "Accepted",
                "invitation_token_used": True,
                "invitation_token_hash": None,
                "invitation_accepted_at": now,
                "updated_at": now,
            }
        },
        return_document=ReturnDocument.AFTER,
    )

    if activated_doc is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This invitation has already been used.",
        )

    return ActivateAccountResponse(
        activated=True,
        message="Your account has been activated successfully! You can now log in using your registered email address and password.",
        email_masked=mask_email(activated_doc["email"]),
    )
