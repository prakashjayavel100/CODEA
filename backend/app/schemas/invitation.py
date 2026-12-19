from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

InstitutionType = Literal["School", "College"]


class StudentInviteRequest(BaseModel):
    """Schema used by college admin to create a pending student and send email invitation."""

    full_name: str = Field(..., min_length=2, max_length=120)
    student_id: str = Field(..., min_length=2, max_length=60)
    email: EmailStr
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


class StudentInvitationItemResponse(BaseModel):
    student_record_id: str
    full_name: str
    student_id: str
    email: str
    college_id: str
    college_name: str
    department_or_class: str
    year_or_class: str
    account_status: str
    invitation_status: str
    invitation_created_at: Optional[datetime] = None
    invitation_sent_at: Optional[datetime] = None
    invitation_expires_at: Optional[datetime] = None
    invitation_accepted_at: Optional[datetime] = None
    invitation_attempt_count: int = 0
    invitation_last_error: Optional[str] = None


class StudentInviteActionResponse(BaseModel):
    student: dict
    invitation: StudentInvitationItemResponse
    email_sent: bool
    smtp_accepted: bool
    message: str
    error_detail: Optional[str] = None


class ValidateInvitationResponse(BaseModel):
    valid: bool
    status: Literal["valid", "expired", "used", "invalid"]
    message: str
    full_name: Optional[str] = None
    email_masked: Optional[str] = None
    college_name: Optional[str] = None
    expires_at: Optional[datetime] = None


class ActivateAccountRequest(BaseModel):
    token: str = Field(..., min_length=16, max_length=256)
    password: str = Field(..., min_length=8, max_length=128)
    confirm_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("token")
    @classmethod
    def clean_token(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Invitation token is required.")
        return cleaned

    @field_validator("password")
    @classmethod
    def check_password_strength(cls, value: str) -> str:
        if len(value) < 8:
            raise ValueError("Password must be at least 8 characters long.")
        has_letter = any(c.isalpha() for c in value)
        has_digit = any(c.isdigit() for c in value)
        if not (has_letter and has_digit):
            raise ValueError("Password must contain at least one letter and one number.")
        return value

    @model_validator(mode="after")
    def verify_passwords_match(self) -> "ActivateAccountRequest":
        if self.password != self.confirm_password:
            raise ValueError("Passwords do not match.")
        return self


class ActivateAccountResponse(BaseModel):
    activated: bool
    message: str
    email_masked: Optional[str] = None
