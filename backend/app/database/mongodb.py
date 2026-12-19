from __future__ import annotations

import logging
from typing import Optional
from pymongo import ASCENDING, DESCENDING, MongoClient
from pymongo.database import Database
from pymongo.errors import PyMongoError

from app.config import get_settings

logger = logging.getLogger(__name__)


class MongoManager:
    """Manages the MongoDB Atlas client, database handle, and collection indexes."""

    def __init__(self) -> None:
        self.client: Optional[MongoClient] = None
        self.db: Optional[Database] = None
        self.connected: bool = False
        self.connection_error: Optional[str] = None

    def connect(self) -> bool:
        settings = get_settings()
        url = (settings.MONGODB_URL or "").strip()

        if not url or url == "YOUR_MONGODB_ATLAS_CONNECTION_STRING":
            self.connected = False
            self.connection_error = (
                "MONGODB_URL is not configured. Set a valid MongoDB Atlas connection string in backend/.env."
            )
            logger.warning(self.connection_error)
            return False

        try:
            self.client = MongoClient(url, serverSelectionTimeoutMS=6000)
            self.client.admin.command("ping")
            self.db = self.client[settings.DATABASE_NAME]
            self.connected = True
            self.connection_error = None
            self.ensure_indexes()
            logger.info("Connected to MongoDB database '%s'.", settings.DATABASE_NAME)
            return True
        except PyMongoError as exc:
            self.connected = False
            self.connection_error = f"MongoDB connection failed: {exc}"
            logger.error(self.connection_error)
            return False

    def ensure_indexes(self) -> None:
        if self.db is None:
            return

        # Colleges
        self.db.colleges.create_index([("college_code", ASCENDING)], unique=True, name="idx_colleges_code_unique")
        self.db.colleges.create_index([("admin_email", ASCENDING)], unique=True, name="idx_colleges_admin_email_unique")

        # Students
        self.db.students.create_index([("email", ASCENDING)], unique=True, name="idx_students_email_unique")
        self.db.students.create_index([("student_id", ASCENDING)], unique=True, name="idx_students_student_id_unique")
        self.db.students.create_index([("college_id", ASCENDING)], name="idx_students_college_id")
        self.db.students.create_index(
            [("college_id", ASCENDING), ("total_points", DESCENDING), ("completed_activities", DESCENDING)],
            name="idx_students_college_leaderboard",
        )
        self.db.students.create_index(
            [("invitation_token_hash", ASCENDING)],
            sparse=True,
            name="idx_students_invitation_token_hash",
        )
        self.db.students.create_index(
            [("college_id", ASCENDING), ("invitation_status", ASCENDING)],
            name="idx_students_college_invitation_status",
        )

        # Activities
        self.db.activities.create_index([("slug", ASCENDING)], unique=True, name="idx_activities_slug_unique")
        self.db.activities.create_index([("is_active", ASCENDING), ("display_order", ASCENDING)], name="idx_activities_active_order")

        # Submissions
        self.db.submissions.create_index([("student_id", ASCENDING), ("created_at", DESCENDING)], name="idx_submissions_student_created")
        self.db.submissions.create_index([("college_id", ASCENDING), ("created_at", DESCENDING)], name="idx_submissions_college_created")
        self.db.submissions.create_index([("activity_id", ASCENDING)], name="idx_submissions_activity_id")
        self.db.submissions.create_index([("student_id", ASCENDING), ("image_hashes", ASCENDING)], name="idx_submissions_student_hashes")
        self.db.submissions.create_index([("verification_status", ASCENDING)], name="idx_submissions_status")

        # Badges & Student Badges
        self.db.badges.create_index([("slug", ASCENDING)], unique=True, name="idx_badges_slug_unique")
        self.db.student_badges.create_index(
            [("student_id", ASCENDING), ("badge_id", ASCENDING)],
            unique=True,
            name="idx_student_badges_unique",
        )

        # Points Transactions — unique per submission_id or quiz_attempt_id (partial indexes so both types coexist)
        existing_tx_indexes = {}
        try:
            existing_tx_indexes = self.db.points_transactions.index_information()
        except Exception:
            existing_tx_indexes = {}

        sub_idx = existing_tx_indexes.get("idx_points_tx_submission_unique")
        if sub_idx and "partialFilterExpression" not in sub_idx:
            try:
                self.db.points_transactions.drop_index("idx_points_tx_submission_unique")
            except Exception:
                pass

        try:
            self.db.points_transactions.create_index(
                [("submission_id", ASCENDING)],
                unique=True,
                partialFilterExpression={"submission_id": {"$exists": True}},
                name="idx_points_tx_submission_unique",
            )
            self.db.points_transactions.create_index(
                [("quiz_attempt_id", ASCENDING)],
                unique=True,
                partialFilterExpression={"quiz_attempt_id": {"$exists": True}},
                name="idx_points_tx_quiz_attempt_unique",
            )
        except Exception:
            # Fallback for lightweight mock backends that do not support $exists in partial indexes
            self.db.points_transactions.create_index(
                [("submission_id", ASCENDING)],
                sparse=True,
                name="idx_points_tx_submission_sparse",
            )
            self.db.points_transactions.create_index(
                [("quiz_attempt_id", ASCENDING)],
                sparse=True,
                name="idx_points_tx_quiz_attempt_sparse",
            )

        self.db.points_transactions.create_index(
            [("student_id", ASCENDING), ("created_at", DESCENDING)],
            name="idx_points_tx_student_created",
        )
        self.db.points_transactions.create_index(
            [("student_id", ASCENDING), ("transaction_type", ASCENDING)],
            name="idx_points_tx_student_type",
        )

        # Exclusive Before-Activity Location Locks (10m radius, 30 min validity)
        self.db.location_locks.create_index(
            [("college_id", ASCENDING), ("status", ASCENDING), ("expires_at", DESCENDING)],
            name="idx_location_locks_college_active",
        )
        self.db.location_locks.create_index(
            [("student_id", ASCENDING), ("status", ASCENDING)],
            name="idx_location_locks_student_active",
        )

        # RAG Daily Quiz Collections
        self.db.quiz_documents.create_index(
            [("slug", ASCENDING)],
            unique=True,
            name="idx_quiz_documents_slug_unique",
        )
        self.db.quiz_document_versions.create_index(
            [("document_id", ASCENDING), ("version", DESCENDING)],
            unique=True,
            name="idx_quiz_doc_versions_unique",
        )
        self.db.quiz_document_versions.create_index(
            [("status", ASCENDING), ("is_active", ASCENDING)],
            name="idx_quiz_doc_versions_active",
        )
        self.db.quiz_chunks.create_index(
            [("document_id", ASCENDING), ("document_version", ASCENDING), ("day_number", ASCENDING), ("chunk_index", ASCENDING)],
            name="idx_quiz_chunks_doc_day",
        )
        self.db.quiz_daily_schedule.create_index(
            [("scope", ASCENDING)],
            unique=True,
            name="idx_quiz_schedule_scope_unique",
        )
        self.db.quiz_questions.create_index(
            [("document_id", ASCENDING), ("document_version", ASCENDING), ("day_number", ASCENDING), ("is_active", ASCENDING)],
            name="idx_quiz_questions_doc_day",
        )
        self.db.quiz_attempts.create_index(
            [("student_id", ASCENDING), ("submitted_at", DESCENDING)],
            name="idx_quiz_attempts_student_submitted",
        )
        self.db.quiz_attempts.create_index(
            [("student_id", ASCENDING), ("day_number", ASCENDING), ("completion_status", ASCENDING)],
            name="idx_quiz_attempts_student_day",
        )

        # Daily Completions & Configurable Streak Rules
        self.db.daily_completions.create_index(
            [("student_id", ASCENDING), ("completion_date", ASCENDING)],
            unique=True,
            name="idx_daily_completions_student_date_unique",
        )
        self.db.daily_completions.create_index(
            [("college_id", ASCENDING), ("completion_date", DESCENDING)],
            name="idx_daily_completions_college_date",
        )
        self.db.daily_streak_rules.create_index(
            [("scope_key", ASCENDING)],
            unique=True,
            name="idx_daily_streak_rules_scope_unique",
        )

    def close(self) -> None:
        if self.client is not None:
            self.client.close()
        self.client = None
        self.db = None
        self.connected = False


mongo_manager = MongoManager()


def get_db() -> Database:
    """FastAPI dependency returning the active database instance or raising 503."""
    if not mongo_manager.connected or mongo_manager.db is None:
        if not mongo_manager.connect() or mongo_manager.db is None:
            from fastapi import HTTPException, status

            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=mongo_manager.connection_error or "Database connection is unavailable.",
            )
    return mongo_manager.db
