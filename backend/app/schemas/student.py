from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional
from pydantic import BaseModel, EmailStr, Field, field_validator


InstitutionType = Literal["School", "College"]


class CollegeStudentCreateRequest(BaseModel):
    """Schema used by a college admin to create a student account."""

    full_name: str = Field(..., min_length=2, max_length=120)
    student_id: str = Field(..., min_length=2, max_length=60)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    institution_type: InstitutionType = "College"
    department_or_class: str = Field(..., min_length=1, max_length=100)
    year_or_class: str = Field(..., min_length=1, max_length=60)
    city: str = Field(..., min_length=2, max_length=80)
    state: str = Field(..., min_length=2, max_length=80)
    avatar_url: Optional[str] = Field(default="", max_length=500)

    @field_validator(
        "full_name",
        "student_id",
        "department_or_class",
        "year_or_class",
        "city",
        "state",
    )
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("This field cannot be blank.")
        return cleaned

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class CollegeStudentUpdateRequest(BaseModel):
    """Schema used by a college admin to update a student belonging to their college."""

    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    institution_type: Optional[InstitutionType] = None
    department_or_class: Optional[str] = Field(default=None, min_length=1, max_length=100)
    year_or_class: Optional[str] = Field(default=None, min_length=1, max_length=60)
    city: Optional[str] = Field(default=None, min_length=2, max_length=80)
    state: Optional[str] = Field(default=None, min_length=2, max_length=80)
    password: Optional[str] = Field(default=None, min_length=8, max_length=128)
    is_active: Optional[bool] = None


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class StudentProfileUpdate(BaseModel):
    """Fields a student may safely edit on their own profile (college_id and student_id are locked)."""

    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    department_or_class: Optional[str] = Field(default=None, min_length=1, max_length=100)
    year_or_class: Optional[str] = Field(default=None, min_length=1, max_length=60)
    city: Optional[str] = Field(default=None, min_length=2, max_length=80)
    state: Optional[str] = Field(default=None, min_length=2, max_length=80)
    avatar_url: Optional[str] = Field(default=None, max_length=500)

    @field_validator(
        "full_name",
        "department_or_class",
        "year_or_class",
        "city",
        "state",
    )
    @classmethod
    def strip_optional_text(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Updated value cannot be blank.")
        return cleaned


class StudentPublicResponse(BaseModel):
    id: str
    full_name: str
    student_id: str
    email: str
    college_id: str
    college_name: str
    institution_name: str
    institution_type: str
    department_or_class: str
    year_or_class: str
    city: str
    state: str
    avatar_url: str
    total_points: int
    completed_activities: int
    badges_earned: int = 0
    rank: Optional[int] = None
    current_streak: int = 0
    longest_streak: int = 0
    total_qualifying_days: int = 0
    last_qualifying_date: Optional[str] = None
    is_active: bool = True
    is_demo: bool = False
    account_status: str = "active"
    invitation_status: Optional[str] = None
    invitation_created_at: Optional[datetime] = None
    invitation_sent_at: Optional[datetime] = None
    invitation_expires_at: Optional[datetime] = None
    invitation_accepted_at: Optional[datetime] = None
    invitation_attempt_count: int = 0
    invitation_last_error: Optional[str] = None
    college_location: Optional[dict] = None
    created_at: datetime


class StudentAuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str = "student"
    student: StudentPublicResponse
