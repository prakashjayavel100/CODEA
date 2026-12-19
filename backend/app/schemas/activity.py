from __future__ import annotations

from datetime import datetime
from typing import Any, List, Literal, Optional
from pydantic import BaseModel, Field, field_validator


class ActivityResponse(BaseModel):
    id: str
    slug: str
    activity_name: str
    activity_type: str
    category: str
    description: str
    instructions: List[str]
    required_proof: str
    points: int
    difficulty: str
    image_url: str
    requires_before_after: bool = True
    minimum_ai_score: int = 60
    is_primary: bool = False
    is_active: bool = True


class ScoreBreakdown(BaseModel):
    activity_relevance: int = Field(default=0, ge=0, le=25)
    location_consistency: int = Field(default=0, ge=0, le=25)
    measurable_impact: int = Field(default=0, ge=0, le=35)
    photo_clarity: int = Field(default=0, ge=0, le=15)


def _normalize_evidence_quality(value: Any) -> str:
    if not isinstance(value, str):
        raise ValueError("evidence_quality must be a string")
    cleaned = value.strip().lower()
    mapping = {
        "very_low": "low",
        "very low": "low",
        "poor": "poor",
        "low": "low",
        "fair": "fair",
        "medium": "medium",
        "moderate": "medium",
        "good": "good",
        "high": "high",
        "excellent": "excellent",
    }
    if cleaned not in mapping:
        raise ValueError(f"Unsupported evidence_quality: {value}")
    return mapping[cleaned]


def _normalize_recommendation(value: Any) -> str:
    if not isinstance(value, str):
        raise ValueError("recommendation must be a string")
    cleaned = value.strip().lower()
    if cleaned in {"approve", "approved", "accept", "pass"}:
        return "approve"
    if cleaned in {"reject", "rejected", "deny", "fail"}:
        return "reject"
    if cleaned in {"retry", "uncertain", "inconclusive"}:
        return "retry"
    raise ValueError(f"Unsupported recommendation: {value}")


class CleaningAiEvaluation(BaseModel):
    """Strict Pydantic validation schema for Groq Qwen cleaning-activity analysis."""

    activity_match: bool
    same_location_visual_match: bool
    detected_activity: str = Field(default="Unknown", min_length=2, max_length=120)
    before_condition: str = Field(..., min_length=3, max_length=500)
    after_condition: str = Field(..., min_length=3, max_length=500)
    improvement_score: int = Field(..., ge=0, le=100)
    cleanliness_improvement_score: Optional[int] = Field(default=None, ge=0, le=100)
    cleaning_completion_percent: Optional[int] = Field(default=None, ge=0, le=100)
    grade: Optional[str] = Field(default=None, max_length=10)
    cleaned_items: List[str] = Field(default_factory=list)
    remaining_items: List[str] = Field(default_factory=list)
    cleaning_summary: str = Field(..., min_length=3, max_length=600)
    evidence_quality: Literal["poor", "low", "fair", "medium", "good", "high", "excellent"]
    recommendation: Literal["approve", "reject", "retry"]
    reason: str = Field(..., min_length=3, max_length=700)
    score_breakdown: Optional[ScoreBreakdown] = None
    visual_evidence_details: List[str] = Field(default_factory=list)
    improvement_tips: List[str] = Field(default_factory=list)

    @field_validator("evidence_quality", mode="before")
    @classmethod
    def validate_quality(cls, v: Any) -> str:
        return _normalize_evidence_quality(v)

    @field_validator("recommendation", mode="before")
    @classmethod
    def validate_rec(cls, v: Any) -> str:
        return _normalize_recommendation(v)


class GeneralActivityAiEvaluation(BaseModel):
    """Strict Pydantic validation schema for non-cleaning eco-activities (no cleaning score)."""

    activity_match: bool
    same_location_visual_match: bool
    detected_activity: str = Field(default="Unknown", min_length=2, max_length=120)
    before_condition: str = Field(..., min_length=3, max_length=500)
    after_condition: str = Field(..., min_length=3, max_length=500)
    activity_score: int = Field(..., ge=0, le=100)
    cleaning_completion_percent: Optional[int] = Field(default=None, ge=0, le=100)
    grade: Optional[str] = Field(default=None, max_length=10)
    cleaned_items: List[str] = Field(default_factory=list)
    remaining_items: List[str] = Field(default_factory=list)
    activity_summary: str = Field(..., min_length=3, max_length=600)
    evidence_quality: Literal["poor", "low", "fair", "medium", "good", "high", "excellent"]
    recommendation: Literal["approve", "reject", "retry"]
    reason: str = Field(..., min_length=3, max_length=700)
    score_breakdown: Optional[ScoreBreakdown] = None
    visual_evidence_details: List[str] = Field(default_factory=list)
    improvement_tips: List[str] = Field(default_factory=list)

    @field_validator("evidence_quality", mode="before")
    @classmethod
    def validate_quality(cls, v: Any) -> str:
        return _normalize_evidence_quality(v)

    @field_validator("recommendation", mode="before")
    @classmethod
    def validate_rec(cls, v: Any) -> str:
        return _normalize_recommendation(v)


class GpsCaptureMetadata(BaseModel):
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    accuracy: Optional[float] = Field(default=None, ge=0.0, le=10000.0)
    timestamp: datetime


class VerificationCheckItem(BaseModel):
    key: str
    label: str
    status: Literal["passed", "failed", "pending", "skipped"]
    detail: str


class SubmissionResponse(BaseModel):
    id: str
    student_id: str
    student_name: str = ""
    student_register_id: str = ""
    student_total_points: int = 0
    student_rank: Optional[int] = None
    college_id: str
    college_name: str = ""
    activity_id: str
    activity_name: str
    activity_type: str = "cleaning"
    activity_image_url: str
    activity_points: int
    description: str

    before_image_url: str
    after_image_url: str
    before_annotated_image_url: Optional[str] = None
    after_annotated_image_url: Optional[str] = None
    yolo_model: Optional[str] = None
    yolo_detection_result: Optional[dict[str, Any]] = None
    before_latitude: float
    before_longitude: float
    before_accuracy: Optional[float] = None
    before_timestamp: datetime
    after_latitude: float
    after_longitude: float
    after_accuracy: Optional[float] = None
    after_timestamp: datetime

    college_distance_before: Optional[float] = None
    college_distance_after: Optional[float] = None
    distance_between_captures: Optional[float] = None
    college_snapshot: Optional[dict] = None
    gps_verification_status: str
    gps_verification_reason: Optional[str] = None

    ai_model: Optional[str] = None
    ai_verification_result: Optional[dict[str, Any]] = None
    cleanliness_improvement_score: Optional[int] = None
    improvement_score: Optional[int] = None
    activity_verification_score: Optional[int] = None
    verification_status: str
    status_code: str = "pending"
    verification_checks: List[VerificationCheckItem] = Field(default_factory=list)
    rejection_reason: Optional[str] = None
    points_awarded: int = 0
    points_transaction_id: Optional[str] = None
    can_retry_ai: bool = False

    created_at: datetime
    verified_at: Optional[datetime] = None


class LeaderboardEntryResponse(BaseModel):
    rank: int
    student_record_id: str
    full_name: str
    avatar_url: str
    college_id: str
    college_name: str
    department_or_class: str
    total_points: int
    completed_activities: int
    is_demo: bool = False
    is_current_student: bool = False


class LeaderboardResponse(BaseModel):
    entries: List[LeaderboardEntryResponse]
    total_students: int
    current_student_rank: Optional[int] = None
    includes_demo_accounts: bool = False
    scope: str = "college"


class BadgeResponse(BaseModel):
    id: str
    slug: str
    badge_name: str
    description: str
    points_requirement: Optional[int] = None
    activity_requirement: Optional[int] = None
    category_requirement: Optional[str] = None
    streak_requirement: Optional[int] = None
    monthly_requirement: bool = False
    achievement_type: Optional[str] = None
    image_url: str
    earned: bool = False
    awarded_at: Optional[datetime] = None
    progress_percent: int = 0
    progress_label: str = ""


class BadgesOverviewResponse(BaseModel):
    total_points: int
    completed_activities: int
    current_level: str
    next_level_points: Optional[int] = None
    earned_badges: List[BadgeResponse]
    locked_badges: List[BadgeResponse]
    next_badge: Optional[BadgeResponse] = None


class StudentDashboardResponse(BaseModel):
    student: dict
    college: dict
    stats: dict
    progress: dict
    recent_activities: List[SubmissionResponse]
    leaderboard_preview: List[LeaderboardEntryResponse]
    daily_motivation: str
    streak_summary: Optional[dict] = None


class CollegeDashboardResponse(BaseModel):
    college: dict
    stats: dict
    top_students: List[LeaderboardEntryResponse]
    recent_submissions: List[SubmissionResponse]
