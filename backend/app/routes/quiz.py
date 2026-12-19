from __future__ import annotations

import io
from typing import Optional

from fastapi import APIRouter, Body, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import StreamingResponse
from pymongo.database import Database

from app.database.mongodb import get_db
from app.schemas.quiz import (
    QuizAttemptResponse,
    QuizDocumentResponse,
    QuizStartRequest,
    QuizStartResponse,
    QuizSubmitRequest,
    QuizTodayOverviewResponse,
    ScheduleResponse,
    ScheduleUpdateRequest,
)
from app.services.quiz_generation_service import generate_questions_for_day
from app.services.quiz_service import (
    get_quiz_schedule,
    get_student_attempt_detail,
    get_student_attempts_history,
    get_student_today_overview,
    start_student_quiz,
    submit_student_quiz,
    update_active_learning_day,
)
from app.services.rag_pdf_service import (
    get_active_curriculum_version,
    list_quiz_documents,
    upload_and_index_quiz_pdf,
)
from app.utils.image_storage import load_media_file_from_db
from app.utils.security import get_current_college_admin, get_current_student, parse_object_id

router = APIRouter(tags=["Daily Green Quiz"])


# ---------------------------------------------------------------------------
# COLLEGE ADMIN ENDPOINTS — QUIZ CONTENT & DAILY SCHEDULE MANAGEMENT
# ---------------------------------------------------------------------------


@router.get("/api/college/quiz/documents", response_model=list[QuizDocumentResponse])
def admin_list_quiz_documents(
    _admin: dict = Depends(get_current_college_admin),
    db: Database = Depends(get_db),
):
    return list_quiz_documents(db)


@router.post(
    "/api/college/quiz/documents/upload",
    response_model=QuizDocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def admin_upload_quiz_pdf(
    file: UploadFile = File(...),
    title: str = Form(...),
    topic: str = Form("Daily Green Education Curriculum"),
    target_document_id: Optional[str] = Form(None),
    admin: dict = Depends(get_current_college_admin),
    db: Database = Depends(get_db),
):
    pdf_bytes = await file.read()
    try:
        return upload_and_index_quiz_pdf(
            db,
            filename=file.filename or "curriculum.pdf",
            content_type=file.content_type,
            pdf_bytes=pdf_bytes,
            title=title,
            topic=topic,
            uploaded_by_admin_oid=admin["_id"],
            target_document_id=target_document_id or None,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Failed to parse and index PDF: {exc}",
        ) from exc


@router.get("/api/college/quiz/documents/{doc_id}/versions/{version}/preview")
def admin_preview_quiz_pdf(
    doc_id: str,
    version: int,
    _admin: dict = Depends(get_current_college_admin),
    db: Database = Depends(get_db),
):
    doc_oid = parse_object_id(doc_id, "document_id")
    ver_doc = db.quiz_document_versions.find_one({"document_id": doc_oid, "version": int(version)})
    if not ver_doc or not ver_doc.get("gridfs_file_id"):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="PDF version not found.")

    loaded = load_media_file_from_db(db, ver_doc["gridfs_file_id"])
    if loaded is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="PDF binary missing from database.")

    raw_bytes, content_type = loaded
    filename = ver_doc.get("filename", f"curriculum-v{version}.pdf")
    return StreamingResponse(
        io.BytesIO(raw_bytes),
        media_type=content_type or "application/pdf",
        headers={
            "Content-Disposition": f'inline; filename="{filename}"',
            "Cache-Control": "private, max-age=300",
        },
    )


@router.get("/api/college/quiz/schedule", response_model=ScheduleResponse)
def admin_get_quiz_schedule(
    _admin: dict = Depends(get_current_college_admin),
    db: Database = Depends(get_db),
):
    return get_quiz_schedule(db)


@router.put("/api/college/quiz/schedule", response_model=ScheduleResponse)
def admin_update_quiz_schedule(
    payload: ScheduleUpdateRequest,
    _admin: dict = Depends(get_current_college_admin),
    db: Database = Depends(get_db),
):
    try:
        return update_active_learning_day(db, active_day=payload.active_day)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/api/college/quiz/days/{day_number}/generate")
def admin_generate_questions_for_day(
    day_number: int,
    count: int = Query(default=10, ge=1, le=15),
    _admin: dict = Depends(get_current_college_admin),
    db: Database = Depends(get_db),
):
    if day_number < 1 or day_number > 30:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="day_number must be between 1 and 30.")

    active_ver = get_active_curriculum_version(db)
    if not active_ver:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No active curriculum PDF has been indexed yet.",
        )

    try:
        inserted = generate_questions_for_day(
            db,
            document_id=active_ver["document_id"],
            document_version=int(active_ver["version"]),
            day_number=day_number,
            count=count,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    total_pool = db.quiz_questions.count_documents(
        {
            "document_id": active_ver["document_id"],
            "document_version": int(active_ver["version"]),
            "day_number": day_number,
            "is_active": True,
        }
    )
    return {
        "day_number": day_number,
        "document_version": int(active_ver["version"]),
        "newly_generated": len(inserted),
        "total_pool_size": int(total_pool),
    }


@router.get("/api/college/quiz/days/{day_number}/questions")
def admin_list_day_questions(
    day_number: int,
    _admin: dict = Depends(get_current_college_admin),
    db: Database = Depends(get_db),
):
    active_ver = get_active_curriculum_version(db)
    if not active_ver:
        return {"day_number": day_number, "questions": []}

    docs = list(
        db.quiz_questions.find(
            {
                "document_id": active_ver["document_id"],
                "document_version": int(active_ver["version"]),
                "day_number": int(day_number),
                "is_active": True,
            }
        ).sort("created_at", -1)
    )
    return {
        "day_number": day_number,
        "document_version": int(active_ver["version"]),
        "questions": [
            {
                "id": str(q["_id"]),
                "question": q["question"],
                "options": q["options"],
                "correct_answer": q["correct_answer"],
                "explanation": q.get("explanation", ""),
                "source_page": q.get("source_page", 1),
                "model_used": q.get("model_used", ""),
                "created_at": q.get("created_at"),
            }
            for q in docs
        ],
    }


# ---------------------------------------------------------------------------
# STUDENT ENDPOINTS — DAILY QUIZ EXPERIENCE
# ---------------------------------------------------------------------------


@router.get("/api/quiz/today", response_model=QuizTodayOverviewResponse)
def student_get_today_quiz(
    day_number: Optional[int] = Query(default=None, ge=1, le=30),
    student: dict = Depends(get_current_student),
    db: Database = Depends(get_db),
):
    return get_student_today_overview(db, student=student, day_number=day_number)


@router.post("/api/quiz/start", response_model=QuizStartResponse)
def student_start_quiz(
    payload: Optional[QuizStartRequest] = Body(default=None),
    student: dict = Depends(get_current_student),
    db: Database = Depends(get_db),
):
    try:
        return start_student_quiz(
            db,
            student=student,
            day_number=payload.day_number if payload else None,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@router.post("/api/quiz/{attempt_id}/submit", response_model=QuizAttemptResponse)
def student_submit_quiz(
    attempt_id: str,
    payload: QuizSubmitRequest,
    student: dict = Depends(get_current_student),
    db: Database = Depends(get_db),
):
    attempt_oid = parse_object_id(attempt_id, "attempt_id")
    try:
        return submit_student_quiz(
            db,
            attempt_oid=attempt_oid,
            student=student,
            answers=payload.answers,
        )
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except FileExistsError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.get("/api/quiz/attempts/me", response_model=list[QuizAttemptResponse])
def student_list_my_attempts(
    student: dict = Depends(get_current_student),
    db: Database = Depends(get_db),
):
    return get_student_attempts_history(db, student_oid=student["_id"])


@router.get("/api/quiz/attempts/{attempt_id}", response_model=QuizAttemptResponse)
def student_get_attempt_detail(
    attempt_id: str,
    student: dict = Depends(get_current_student),
    db: Database = Depends(get_db),
):
    attempt_oid = parse_object_id(attempt_id, "attempt_id")
    try:
        return get_student_attempt_detail(db, attempt_oid=attempt_oid, student_oid=student["_id"])
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
