"""Authentication and user data-rights endpoints (/auth/* and /me/*)."""

from typing import Any

from fastapi import APIRouter, Depends, Request, Response, status
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session

from business_agent.api.deps import get_current_user, get_google_oauth_client
from business_agent.config import Settings, get_settings
from business_agent.database import (
    ApprovalRepository,
    AuditLogRepository,
    CompanyRepository,
    ContactRepository,
    DealRepository,
    InvoiceRepository,
    MeetingRepository,
    PromiseRepository,
    User,
    get_db,
    set_current_user_id,
)
from business_agent.services.auth import (
    GoogleOAuthClient,
    authenticate_google_code,
    authenticate_password,
    rotate_refresh_token,
)

router = APIRouter(tags=["auth"])


class LoginRequest(BaseModel):
    """Email + password login payload."""

    email: EmailStr
    password: str


class GoogleCallbackRequest(BaseModel):
    """Google OAuth callback payload."""

    code: str
    redirect_uri: str | None = None


class RefreshRequest(BaseModel):
    """Refresh token rotation payload."""

    refresh_token: str


class TokenResponse(BaseModel):
    """JWT access + refresh token response."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class UserExportResponse(BaseModel):
    """User data export payload (GDPR-style right of access)."""

    user: dict[str, Any]
    companies: list[dict[str, Any]]
    contacts: list[dict[str, Any]]
    deals: list[dict[str, Any]]
    meetings: list[dict[str, Any]]
    promises: list[dict[str, Any]]
    invoices: list[dict[str, Any]]
    approvals: list[dict[str, Any]]
    audit_log: list[dict[str, Any]]


@router.post("/auth/login", response_model=TokenResponse)
def login(
    body: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> TokenResponse:
    """Authenticate with email and password and issue JWT + refresh token."""
    user, pair = authenticate_password(
        db, email=body.email, password=body.password, settings=settings
    )
    request.state.user_id = user.id
    return TokenResponse(
        access_token=pair.access_token,
        refresh_token=pair.refresh_token,
        token_type=pair.token_type,
    )


@router.post("/auth/google/callback", response_model=TokenResponse)
def google_callback(
    body: GoogleCallbackRequest,
    request: Request,
    db: Session = Depends(get_db),  # noqa: B008
    oauth_client: GoogleOAuthClient = Depends(get_google_oauth_client),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> TokenResponse:
    """Exchange Google OAuth code (identity-only scopes) and issue JWT + refresh token."""
    user, pair = authenticate_google_code(
        db,
        code=body.code,
        redirect_uri=body.redirect_uri,
        oauth_client=oauth_client,
        settings=settings,
    )
    request.state.user_id = user.id
    return TokenResponse(
        access_token=pair.access_token,
        refresh_token=pair.refresh_token,
        token_type=pair.token_type,
    )


@router.post("/auth/refresh", response_model=TokenResponse)
def refresh_tokens(
    body: RefreshRequest,
    request: Request,
    db: Session = Depends(get_db),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> TokenResponse:
    """Rotate a valid refresh token and return a new access + refresh pair."""
    user_id, pair = rotate_refresh_token(db, refresh_token=body.refresh_token, settings=settings)
    request.state.user_id = user_id
    return TokenResponse(
        access_token=pair.access_token,
        refresh_token=pair.refresh_token,
        token_type=pair.token_type,
    )


@router.get("/me/export", response_model=UserExportResponse)
def export_my_data(
    current_user: User = Depends(get_current_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> UserExportResponse:
    """Export all user-scoped data for the authenticated user."""
    uid = current_user.id
    set_current_user_id(db, uid)

    return UserExportResponse(
        user={
            "id": str(current_user.id),
            "email": current_user.email,
            "timezone": current_user.timezone,
            "locale": current_user.locale,
            "currency": current_user.currency,
            "plan": current_user.plan,
            "created_at": current_user.created_at.isoformat(),
        },
        companies=[
            {"id": str(c.id), "name": c.name, "domain": c.domain, "industry": c.industry}
            for c in CompanyRepository(db, uid).list_all()
        ],
        contacts=[
            {"id": str(c.id), "name": c.name, "email": c.email, "role": c.role}
            for c in ContactRepository(db, uid).list_all()
        ],
        deals=[
            {"id": str(d.id), "stage": d.stage, "value": str(d.value) if d.value else None}
            for d in DealRepository(db, uid).list_all()
        ],
        meetings=[
            {"id": str(m.id), "start_at": m.start_at.isoformat() if m.start_at else None}
            for m in MeetingRepository(db, uid).list_all()
        ],
        promises=[
            {
                "id": str(p.id),
                "owner": p.owner,
                "description": p.description,
                "status": p.status,
            }
            for p in PromiseRepository(db, uid).list_all()
        ],
        invoices=[
            {
                "id": str(i.id),
                "number": i.number,
                "amount": str(i.amount) if i.amount else None,
                "currency": i.currency,
                "status": i.status,
            }
            for i in InvoiceRepository(db, uid).list_all()
        ],
        approvals=[
            {"id": str(a.id), "agent": a.agent, "action_type": a.action_type, "status": a.status}
            for a in ApprovalRepository(db, uid).list_all()
        ],
        audit_log=[
            {"id": a.id, "actor": a.actor, "action": a.action, "trace_id": a.trace_id}
            for a in AuditLogRepository(db, uid).list_all()
        ],
    )


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_my_account(
    request: Request,
    current_user: User = Depends(get_current_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> Response:
    """Delete the authenticated user and cascade-delete all user data."""
    set_current_user_id(db, current_user.id)
    db.delete(current_user)
    db.commit()
    request.state.skip_audit = True
    return Response(status_code=status.HTTP_204_NO_CONTENT)
