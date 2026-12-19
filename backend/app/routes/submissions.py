from __future__ import annotations

from typing import Any, List, Optional
from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from pymongo.database import Database

from app.database.mongodb import get_db
from app.schemas.activity import SubmissionResponse
from app.services.history_service import (
    get_college_submission,
    get_student_submission,
    list_college_submissions,
    list_student_submissions,
)
from app.services.submission_service import (
    create_camera_submission,
    delete_college_submission,
    retry_submission_ai_verification,
)
from app.utils.security import get_current_college_admin, get_current_student

router = APIRouter(tags=["Submissions"])


@router.post("/api/submissions", response_model=SubmissionResponse, status_code=status.HTTP_201_CREATED)
def submit_gps_activity(
    activity_id: str = Form(...),
    description: str = Form(...),
    before_image: UploadFile = File(...),
    after_image: UploadFile = File(...),
    before_latitude: Optional[float] = Form(default=None),
    before_longitude: Optional[float] = Form(default=None),
    before_accuracy: Optional[float] = Form(default=None),
    before_timestamp: str = Form(...),
    after_latitude: Optional[float] = Form(default=None),
    after_longitude: Optional[float] = Form(default=None),
    after_accuracy: Optional[float] = Form(default=None),
    after_timestamp: str = Form(...),
    current_student: dict[str, Any] = Depends(get_current_student),
    db: Database = Depends(get_db),
) -> SubmissionResponse:
    return create_camera_submission(
        db,
        student=current_student,
        activity_id=activity_id,
        description=description,
        before_image=before_image,
        after_image=after_image,
        before_latitude=before_latitude,
        before_longitude=before_longitude,
        before_accuracy=before_accuracy,
        before_timestamp=before_timestamp,
        after_latitude=after_latitude,
        after_longitude=after_longitude,
        after_accuracy=after_accuracy,
        after_timestamp=after_timestamp,
    )


@router.post("/api/submissions/{submission_id}/retry", response_model=SubmissionResponse)
def retry_submission_verification(
    submission_id: str,
    current_student: dict[str, Any] = Depends(get_current_student),
    db: Database = Depends(get_db),
) -> SubmissionResponse:
    return retry_submission_ai_verification(
        db,
        student=current_student,
        submission_id=submission_id,
    )


@router.get("/api/submissions/me", response_model=List[SubmissionResponse])
def get_my_submissions(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    current_student: dict[str, Any] = Depends(get_current_student),
    db: Database = Depends(get_db),
) -> List[SubmissionResponse]:
    return list_student_submissions(
        db=db,
        student=current_student,
        status_filter=status_filter,
        skip=skip,
        limit=limit,
    )


@router.get("/api/submissions/{submission_id}", response_model=SubmissionResponse)
def get_my_submission_detail(
    submission_id: str,
    current_student: dict[str, Any] = Depends(get_current_student),
    db: Database = Depends(get_db),
) -> SubmissionResponse:
    return get_student_submission(db=db, student=current_student, submission_id=submission_id)


@router.get("/api/college/submissions", response_model=List[SubmissionResponse])
def get_college_submissions(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    student_id: Optional[str] = Query(default=None),
    sort_by: str = Query(default="highest_points", pattern="^(newest|highest_points|highest_score)$"),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=200),
    college: dict[str, Any] = Depends(get_current_college_admin),
    db: Database = Depends(get_db),
) -> List[SubmissionResponse]:
    return list_college_submissions(
        db=db,
        college=college,
        status_filter=status_filter,
        student_record_id=student_id,
        sort_by=sort_by,
        skip=skip,
        limit=limit,
    )


@router.get("/api/college/submissions/{submission_id}", response_model=SubmissionResponse)
def get_college_submission_detail(
    submission_id: str,
    college: dict[str, Any] = Depends(get_current_college_admin),
    db: Database = Depends(get_db),
) -> SubmissionResponse:
    return get_college_submission(db=db, college=college, submission_id=submission_id)


@router.delete("/api/college/submissions/{submission_id}")
def remove_college_submission(
    submission_id: str,
    college: dict[str, Any] = Depends(get_current_college_admin),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return delete_college_submission(db=db, college=college, submission_id=submission_id)
