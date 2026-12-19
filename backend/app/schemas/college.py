from __future__ import annotations

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr, Field, field_validator


class CollegeCreateRequest(BaseModel):
    college_name: str = Field(..., min_length=2, max_length=160)
    college_code: str = Field(..., min_length=2, max_length=50)
    college_email: EmailStr
    admin_name: str = Field(..., min_length=2, max_length=120)
    admin_email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    address: str = Field(..., min_length=3, max_length=240)
    city: str = Field(..., min_length=2, max_length=80)
    state: str = Field(..., min_length=2, max_length=80)
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    allowed_radius_meters: float = Field(default=300.0, ge=50.0, le=5000.0)
    max_gps_accuracy_meters: Optional[float] = Field(default=None, ge=20.0, le=1000.0)

    @field_validator("college_name", "college_code", "admin_name", "address", "city", "state")
    @classmethod
    def strip_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("This field cannot be blank.")
        return cleaned

    @field_validator("college_code")
    @classmethod
    def upper_code(cls, value: str) -> str:
        return value.strip().upper()

    @field_validator("college_email", "admin_email")
    @classmethod
    def lower_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class CollegeLoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def lower_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class CollegeProfileUpdate(BaseModel):
    college_name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    college_email: Optional[EmailStr] = None
    admin_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    address: Optional[str] = Field(default=None, min_length=3, max_length=240)
    city: Optional[str] = Field(default=None, min_length=2, max_length=80)
    state: Optional[str] = Field(default=None, min_length=2, max_length=80)


class CollegeLocationUpdate(BaseModel):
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    allowed_radius_meters: float = Field(default=300.0, ge=50.0, le=5000.0)
    max_gps_accuracy_meters: Optional[float] = Field(default=None, ge=20.0, le=1000.0)
    address: Optional[str] = Field(default=None, min_length=3, max_length=240)
    city: Optional[str] = Field(default=None, min_length=2, max_length=100)
    state: Optional[str] = Field(default=None, min_length=2, max_length=100)


class CollegeLocationResponse(BaseModel):
    college_id: str
    college_name: str
    address: str
    city: str
    state: str
    latitude: float
    longitude: float
    allowed_radius_meters: float
    max_gps_accuracy_meters: float
    updated_at: datetime


class CollegePublicResponse(BaseModel):
    id: str
    college_name: str
    college_code: str
    college_email: str
    admin_name: str
    admin_email: str
    address: str
    city: str
    state: str
    latitude: float
    longitude: float
    allowed_radius_meters: float
    max_gps_accuracy_meters: float
    avatar_url: str = ""
    created_at: datetime
    updated_at: datetime


class CollegeSummaryItem(BaseModel):
    id: str
    college_name: str
    college_code: str
    city: str
    state: str
    allowed_radius_meters: float


class CollegeAuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str = "college_admin"
    college: CollegePublicResponse
