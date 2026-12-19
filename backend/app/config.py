from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Application configuration loaded from backend/.env and environment variables."""

    MONGODB_URL: str = ""
    DATABASE_NAME: str = "green_education"
    JWT_SECRET_KEY: str = ""
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    FRONTEND_URL: str = "http://localhost:5173"

    # Groq Vision AI configuration
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "qwen/qwen3.8-27b"

    # RAG Daily Green Quiz AI & Embedding configuration
    GROQ_QUIZ_MODEL: str = "openai/gpt-oss-20b"
    QUIZ_EMBEDDING_MODEL: str = "BAAI/bge-small-en-v1.5"
    QUIZ_QUESTIONS_PER_ATTEMPT: int = 5
    QUIZ_POOL_TARGET_PER_DAY: int = 10
    QUIZ_TIME_LIMIT_SECONDS: int = 300
    QUIZ_POINTS_PER_CORRECT: int = 5
    QUIZ_COMPLETION_BONUS_POINTS: int = 5

    # YOLO Object Detection configuration
    YOLO_MODEL_NAME: str = "yolo-world-s.onnx"
    YOLO_MODEL_PATH: Path = BASE_DIR / "weights" / "yolo-world-s.onnx"
    YOLO_MODEL_URL: str = "https://huggingface.co/Younicorn/yolo-world-s-ONNX/resolve/main/onnx/model.onnx"
    YOLO_CONFIDENCE_THRESHOLD: float = 0.16
    YOLO_IOU_THRESHOLD: float = 0.45

    # GPS & Automatic Verification Thresholds
    DEFAULT_GEOFENCE_RADIUS_METERS: float = 300.0
    SAME_LOCATION_MAX_DISTANCE_METERS: float = 50.0
    LOCATION_LOCK_RADIUS_METERS: float = 10.0
    BEFORE_AFTER_MAX_MINUTES: int = 30
    MAX_GPS_ACCURACY_METERS: float = 50.0
    MIN_CLEANING_SCORE: int = 60

    # Controlled college registration key (optional; used for X-Setup-Key on POST /api/colleges)
    ADMIN_SETUP_KEY: str = ""

    # Gmail SMTP & Student Email Invitation configuration
    ADMIN_EMAIL: str = ""
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = ""
    SMTP_FROM_NAME: str = "Green Education Platform"
    SMTP_TIMEOUT_SECONDS: int = 20
    INVITATION_TOKEN_EXPIRE_HOURS: int = 1

    # Automatic Daily Streak & Achievement Badge configuration
    STREAK_TIMEZONE: str = "Asia/Kolkata"
    DAILY_REQUIRED_ECO_ACTIVITIES: int = 1
    DAILY_REQUIRED_QUIZZES: int = 1

    # Upload settings
    MAX_UPLOAD_SIZE_MB: int = 8
    UPLOAD_DIR: Path = BASE_DIR / "uploads" / "submissions"

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
