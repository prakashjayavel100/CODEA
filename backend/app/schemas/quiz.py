from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, field_validator, model_validator


class QuizDocumentVersionResponse(BaseModel):
    version: int
    filename: str
    title: str
    topic: str
    status: str  # processing | indexed | failed
    is_active: bool
    file_size_bytes: int
    page_count: int = 0
    days_detected: int = 0
    chunks_count: int = 0
    error_message: Optional[str] = None
    gridfs_file_id: Optional[str] = None
    preview_url: Optional[str] = None
    uploaded_at: datetime
    indexed_at: Optional[datetime] = None


class QuizDocumentResponse(BaseModel):
    id: str
    slug: str
    title: str
    topic: str
    active_version: Optional[int] = None
    latest_version: int
    days_detected: int = 0
    created_at: datetime
    updated_at: datetime
    versions: list[QuizDocumentVersionResponse] = Field(default_factory=list)


class ScheduleDayItem(BaseModel):
    day_number: int
    week_number: int
    topic: str
    chunk_count: int = 0
    question_count: int = 0


class ScheduleResponse(BaseModel):
    active_day: int
    active_week: int
    active_topic: str
    document_id: Optional[str] = None
    document_title: Optional[str] = None
    document_version: Optional[int] = None
    total_days: int = 0
    schedule_days: list[ScheduleDayItem] = Field(default_factory=list)
    updated_at: Optional[datetime] = None


class ScheduleUpdateRequest(BaseModel):
    active_day: int = Field(..., ge=1, le=30)


class GeneratedMcqItem(BaseModel):
    question: str = Field(..., min_length=10, max_length=600)
    options: list[str] = Field(..., min_length=4, max_length=4)
    correct_answer: str = Field(..., min_length=1, max_length=300)
    explanation: str = Field(..., min_length=10, max_length=800)
    source_page: Optional[int] = None

    @field_validator("question", "correct_answer", "explanation", mode="before")
    @classmethod
    def _strip_strings(cls, v: object) -> str:
        if not isinstance(v, str):
            raise ValueError("Expected text string")
        return " ".join(v.strip().split())

    @field_validator("options", mode="before")
    @classmethod
    def _validate_options(cls, v: object) -> list[str]:
        if not isinstance(v, list) or len(v) != 4:
            raise ValueError("Exactly 4 options are required")
        cleaned = [" ".join(str(item).strip().split()) for item in v]
        if any(not opt for opt in cleaned):
            raise ValueError("Options cannot be empty")
        if len({opt.lower() for opt in cleaned}) != 4:
            raise ValueError("All 4 options must be distinct")
        return cleaned

    @model_validator(mode="after")
    def _check_correct_in_options(self) -> "GeneratedMcqItem":
        if self.correct_answer in self.options:
            return self
        # Allow case/whitespace normalization match onto the canonical option string
        lower_map = {opt.lower(): opt for opt in self.options}
        matched = lower_map.get(self.correct_answer.lower())
        if matched:
            self.correct_answer = matched
            return self
        letter_clean = self.correct_answer.strip().upper().removeprefix("OPTION ").rstrip(").:")
        letter_idx_map = {"A": 0, "B": 1, "C": 2, "D": 3, "1": 0, "2": 1, "3": 2, "4": 3}
        if letter_clean in letter_idx_map:
            self.correct_answer = self.options[letter_idx_map[letter_clean]]
            return self
        raise ValueError("correct_answer must match one of the 4 options")


class GeneratedQuizBatch(BaseModel):
    questions: list[GeneratedMcqItem] = Field(default_factory=list)


class StudentQuizQuestionPublic(BaseModel):
    question_id: str
    question: str
    options: list[str]


class QuizStartRequest(BaseModel):
    day_number: Optional[int] = Field(default=None, ge=1, le=30)


class QuizStartResponse(BaseModel):
    attempt_id: str
    day_number: int
    week_number: int
    topic: str
    document_id: str
    document_version: int
    total_questions: int
    time_limit_seconds: int
    questions: list[StudentQuizQuestionPublic]
    started_at: datetime
    expires_at: datetime


class QuizSubmitRequest(BaseModel):
    answers: dict[str, str] = Field(default_factory=dict)


class QuizQuestionReview(BaseModel):
    question_id: str
    question: str
    options: list[str]
    selected_answer: Optional[str] = None
    correct_answer: str
    is_correct: bool
    explanation: str


class QuizAttemptResponse(BaseModel):
    attempt_id: str
    day_number: int
    week_number: int
    topic: str
    document_id: str
    document_version: int
    score: int
    total_questions: int
    accuracy_percent: float
    earned_points: int
    completion_status: str  # in_progress | completed
    submitted_at: Optional[datetime] = None
    started_at: datetime
    results: list[QuizQuestionReview] = Field(default_factory=list)
    updated_total_points: Optional[int] = None
    updated_quiz_points: Optional[int] = None
    updated_rank: Optional[int] = None


class QuizLearningChunk(BaseModel):
    chunk_index: int
    source_page: int
    content: str


class TopicOptionItem(BaseModel):
    day_number: int
    week_number: int
    topic: str
    is_active_today: bool = False
    completed: bool = False
    best_score: Optional[int] = None


class QuizTodayOverviewResponse(BaseModel):
    has_active_document: bool
    quiz_available: bool
    unavailable_reason: Optional[str] = None
    day_number: int
    week_number: int
    topic: str
    document_id: Optional[str] = None
    document_title: Optional[str] = None
    document_version: Optional[int] = None
    learning_portion: str = ""
    learning_chunks: list[QuizLearningChunk] = Field(default_factory=list)
    available_topics: list[TopicOptionItem] = Field(default_factory=list)
    questions_per_attempt: int = 5
    pool_size: int = 0
    time_limit_seconds: int = 300
    points_per_correct: int = 5
    completion_bonus_points: int = 5
    max_points: int = 30
    student_total_points: int = 0
    student_quiz_points: int = 0
    student_completed_quizzes: int = 0
    completed_today: bool = False
    latest_today_attempt: Optional[QuizAttemptResponse] = None
    previous_attempts: list[QuizAttemptResponse] = Field(default_factory=list)
