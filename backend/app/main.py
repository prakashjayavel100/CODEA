from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pymongo.errors import PyMongoError

from app.config import get_settings
from app.database.mongodb import mongo_manager
from app.database.seed import seed_reference_data
from app.routes import activities, admin_monitoring, auth, badges, colleges, dashboard, invitations, leaderboard, location_locks, media, quiz, streaks, students, submissions

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    if mongo_manager.connect() and mongo_manager.db is not None:
        seed_reference_data(mongo_manager.db)
        logger.info("Reference activities and badges verified in MongoDB.")
    else:
        logger.warning("Startup without active MongoDB connection: %s", mongo_manager.connection_error)
    yield
    mongo_manager.close()


settings = get_settings()
settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(
    title="Green Education Platform API",
    description="GPS-Based Environmental Activity Verification & Gamified Student Platform using FastAPI, MongoDB Atlas, and Groq Qwen Vision.",
    version="2.0.0",
    lifespan=lifespan,
)

configured_origins = [
    origin.strip().rstrip("/")
    for origin in (settings.FRONTEND_URL or "").split(",")
    if origin.strip()
]

allowed_origins = {
    *configured_origins,
    "http://localhost:5173",
    "http://127.0.0.1:5173",
}

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(allowed_origins),
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1|192\.168\.\d+\.\d+|10\.\d+\.\d+\.\d+)(:\d+)?$|^https://.*\.vercel\.app$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/uploads", StaticFiles(directory=str(settings.UPLOAD_DIR.parent)), name="uploads")

app.include_router(auth.router)
app.include_router(colleges.router)
app.include_router(students.router)
app.include_router(activities.router)
app.include_router(submissions.router)
app.include_router(leaderboard.router)
app.include_router(badges.router)
app.include_router(dashboard.router)
app.include_router(media.router)
app.include_router(location_locks.router)
app.include_router(quiz.router)
app.include_router(invitations.router)
app.include_router(streaks.router)
app.include_router(admin_monitoring.router)


@app.exception_handler(PyMongoError)
async def pymongo_exception_handler(request: Request, exc: PyMongoError) -> JSONResponse:
    mongo_manager.connected = False
    mongo_manager.connection_error = f"MongoDB error: {exc}"
    logger.error("MongoDB operation failed on %s: %s", request.url.path, exc)
    return JSONResponse(
        status_code=503,
        content={
            "detail": "Database connection failed or is blocked by socket/network permissions. Ensure the backend runs outside any network-restricted sandbox."
        },
    )


@app.get("/health", tags=["System"])
def health_check() -> dict:
    groq_configured = bool((settings.GROQ_API_KEY or "").strip()) and settings.GROQ_API_KEY != "YOUR_GROQ_API_KEY"
    return {
        "status": "ok" if mongo_manager.connected else "degraded",
        "database_connected": mongo_manager.connected,
        "database_name": settings.DATABASE_NAME,
        "database_message": None if mongo_manager.connected else mongo_manager.connection_error,
        "groq_configured": groq_configured,
        "groq_model": settings.GROQ_MODEL,
        "default_geofence_radius_meters": settings.DEFAULT_GEOFENCE_RADIUS_METERS,
    }
