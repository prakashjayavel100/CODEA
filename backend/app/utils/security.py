from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from bson import ObjectId
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pymongo.database import Database
from pymongo.errors import PyMongoError

from app.config import get_settings
from app.database.mongodb import get_db, mongo_manager

_password_hasher = PasswordHasher()
_bearer_scheme = HTTPBearer(auto_error=False)

ROLE_STUDENT = "student"
ROLE_COLLEGE_ADMIN = "college_admin"


def hash_password(password: str) -> str:
    """Hash a plain-text password using Argon2."""
    return _password_hasher.hash(password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plain-text password against an Argon2 hash."""
    try:
        return _password_hasher.verify(password_hash, plain_password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def create_access_token(
    subject: str,
    role: str,
    college_id: str,
    extra_claims: Optional[dict[str, Any]] = None,
) -> str:
    """Create a signed JWT access token embedding subject, role, and college_id."""
    settings = get_settings()
    if not settings.JWT_SECRET_KEY or settings.JWT_SECRET_KEY == "YOUR_SECRET_KEY":
        raise RuntimeError("JWT_SECRET_KEY must be configured in backend/.env")

    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload: dict[str, Any] = {
        "sub": subject,
        "role": role,
        "college_id": college_id,
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    if extra_claims:
        payload.update(extra_claims)
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate a JWT access token."""
    settings = get_settings()
    if not settings.JWT_SECRET_KEY or settings.JWT_SECRET_KEY == "YOUR_SECRET_KEY":
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Server JWT configuration is incomplete.",
        )
    try:
        return jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired. Please sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )


def parse_object_id(value: str, label: str = "ID") -> ObjectId:
    """Parse a string into a BSON ObjectId or raise 400."""
    if not ObjectId.is_valid(value):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid {label} format.",
        )
    return ObjectId(value)


def _extract_payload(credentials: Optional[HTTPAuthorizationCredentials]) -> dict[str, Any]:
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    payload = decode_access_token(credentials.credentials)
    sub = payload.get("sub")
    if not sub or not ObjectId.is_valid(sub):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token subject.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return payload


def _find_one_or_503(collection, query: dict[str, Any]) -> Optional[dict[str, Any]]:
    """Execute a MongoDB auth lookup and convert transient/socket errors into HTTP 503 (preserving CORS)."""
    try:
        return collection.find_one(query)
    except PyMongoError as exc:
        mongo_manager.connected = False
        mongo_manager.connection_error = f"MongoDB query failed: {exc}"
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database connection failed or timed out. Run the backend in a standard terminal with network access to MongoDB Atlas.",
        )


def get_current_student(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_scheme),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    """Resolve and verify an authenticated, active student account."""
    payload = _extract_payload(credentials)
    if payload.get("role") != ROLE_STUDENT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Student credentials are required to access this resource.",
        )

    student = _find_one_or_503(db.students, {"_id": ObjectId(payload["sub"])})
    if not student:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Student account no longer exists.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not student.get("is_active", True):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your student account has been deactivated by your college administrator.",
        )
    if student.get("account_status") == "pending":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account is pending activation. Please activate your account via email.",
        )
    return student


def get_current_college_admin(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_scheme),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    """Resolve and verify an authenticated college administrator."""
    payload = _extract_payload(credentials)
    if payload.get("role") != ROLE_COLLEGE_ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="College administrator access is required.",
        )

    college = _find_one_or_503(db.colleges, {"_id": ObjectId(payload["sub"])})
    if not college:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="College administrator account no longer exists.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return college


def get_current_actor(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_scheme),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    """Resolve either an authenticated student or college administrator for /api/auth/me."""
    payload = _extract_payload(credentials)
    role = payload.get("role")
    oid = ObjectId(payload["sub"])

    if role == ROLE_COLLEGE_ADMIN:
        college = _find_one_or_503(db.colleges, {"_id": oid})
        if not college:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="College account not found.")
        return {"role": ROLE_COLLEGE_ADMIN, "doc": college}

    if role == ROLE_STUDENT:
        student = _find_one_or_503(db.students, {"_id": oid})
        if not student:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Student account not found.")
        if not student.get("is_active", True):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Student account is deactivated.")
        if student.get("account_status") == "pending":
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Student account is pending activation.")
        return {"role": ROLE_STUDENT, "doc": student}

    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid role in authentication token.")
