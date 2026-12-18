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

    # GPS & Automatic Verification Thresholds
    DEFAULT_GEOFENCE_RADIUS_METERS: float = 300.0
    SAME_LOCATION_MAX_DISTANCE_METERS: float = 50.0
    MAX_GPS_ACCURACY_METERS: float = 200.0
    MIN_CLEANING_SCORE: int = 60

    # Controlled college registration key (optional; used for X-Setup-Key on POST /api/colleges)
    ADMIN_SETUP_KEY: str = ""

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
