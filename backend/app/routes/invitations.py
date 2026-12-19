from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Request, status
from pymongo.database import Database

from app.database.mongodb import get_db
from app.schemas.invitation import (
    ActivateAccountRequest,
    ActivateAccountResponse,
    StudentInvitationItemResponse,
    StudentInviteActionResponse,
    StudentInviteRequest,
    ValidateInvitationResponse,
)
from app.services.invitation_service import (
    activate_student_account,
    create_student_and_send_invitation,
    enforce_invitation_rate_limit,
    list_college_invitations,
    resend_student_invitation,
    validate_invitation_token,
)
from app.utils.security import get_current_college_admin

router = APIRouter(tags=["Student Invitations & Activation"])


@router.post(
    "/api/admin/students/invite",
    response_model=StudentInviteActionResponse,
    status_code=status.HTTP_201_CREATED,
)
def admin_invite_student(
    payload: StudentInviteRequest,
    college: dict[str, Any] = Depends(get_current_college_admin),
    db: Database = Depends(get_db),
) -> StudentInviteActionResponse:
    return create_student_and_send_invitation(db, college, payload)


@router.post(
    "/api/admin/students/{student_id}/resend-invitation",
    response_model=StudentInviteActionResponse,
)
def admin_resend_student_invitation(
    student_id: str,
    college: dict[str, Any] = Depends(get_current_college_admin),
    db: Database = Depends(get_db),
) -> StudentInviteActionResponse:
    return resend_student_invitation(db, college, student_id)


@router.get(
    "/api/admin/students/invitations",
    response_model=list[StudentInvitationItemResponse],
)
def admin_list_student_invitations(
    college: dict[str, Any] = Depends(get_current_college_admin),
    db: Database = Depends(get_db),
) -> list[StudentInvitationItemResponse]:
    return list_college_invitations(db, college)


@router.get(
    "/api/auth/validate-invitation",
    response_model=ValidateInvitationResponse,
)
def public_validate_invitation(
    request: Request,
    token: str = Query(..., min_length=1),
    db: Database = Depends(get_db),
) -> ValidateInvitationResponse:
    client_ip = request.client.host if request.client else "unknown"
    enforce_invitation_rate_limit(client_ip)
    return validate_invitation_token(db, token)


@router.post(
    "/api/auth/activate-account",
    response_model=ActivateAccountResponse,
)
def public_activate_account(
    request: Request,
    payload: ActivateAccountRequest,
    db: Database = Depends(get_db),
) -> ActivateAccountResponse:
    client_ip = request.client.host if request.client else "unknown"
    enforce_invitation_rate_limit(client_ip)
    return activate_student_account(db, payload)
