"""Authentication service: password login, refresh rotation, and Google OAuth."""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol

import httpx
from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from business_agent.config import Settings
from business_agent.core.errors import AppError
from business_agent.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_token,
    verify_password,
)
from business_agent.database import RefreshToken, User, set_current_user_id


@dataclass(frozen=True)
class TokenPair:
    """Issued access and refresh tokens."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"


@dataclass(frozen=True)
class GoogleIdentity:
    """Minimal identity profile retrieved from Google OpenID Connect."""

    sub: str
    email: str
    email_verified: bool


class GoogleOAuthClient(Protocol):
    """Protocol for exchanging an OAuth authorization code for a GoogleIdentity."""

    def exchange_code(self, code: str, redirect_uri: str) -> GoogleIdentity: ...


class HttpxGoogleOAuthClient:
    """Google OAuth 2.0 client using minimal identity-only scopes."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def exchange_code(self, code: str, redirect_uri: str) -> GoogleIdentity:
        """Exchange an authorization code for a verified Google identity."""
        if not self.settings.GOOGLE_CLIENT_ID or not self.settings.GOOGLE_CLIENT_SECRET:
            raise AppError(
                code="oauth_not_configured",
                message="Google OAuth is not configured on this server",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        with httpx.Client(timeout=10.0) as client:
            token_resp = client.post(
                self.settings.GOOGLE_TOKEN_URL,
                data={
                    "code": code,
                    "client_id": self.settings.GOOGLE_CLIENT_ID,
                    "client_secret": self.settings.GOOGLE_CLIENT_SECRET,
                    "redirect_uri": redirect_uri,
                    "grant_type": "authorization_code",
                },
            )
            if token_resp.status_code != 200:
                raise AppError(
                    code="oauth_exchange_failed",
                    message="Failed to exchange Google authorization code",
                    status_code=status.HTTP_401_UNAUTHORIZED,
                )

            access_token = token_resp.json().get("access_token")
            if not access_token:
                raise AppError(
                    code="oauth_exchange_failed",
                    message="Google token response missing access_token",
                    status_code=status.HTTP_401_UNAUTHORIZED,
                )

            userinfo_resp = client.get(
                self.settings.GOOGLE_USERINFO_URL,
                headers={"Authorization": f"Bearer {access_token}"},
            )
            if userinfo_resp.status_code != 200:
                raise AppError(
                    code="oauth_userinfo_failed",
                    message="Failed to fetch Google user profile",
                    status_code=status.HTTP_401_UNAUTHORIZED,
                )

            info = userinfo_resp.json()
            sub = info.get("sub")
            email = info.get("email")
            email_verified = bool(info.get("email_verified", False))
            if not sub or not email:
                raise AppError(
                    code="oauth_userinfo_invalid",
                    message="Google profile missing required identity fields",
                    status_code=status.HTTP_401_UNAUTHORIZED,
                )
            return GoogleIdentity(sub=str(sub), email=str(email), email_verified=email_verified)


def _issue_token_pair(session: Session, user_id: uuid.UUID, settings: Settings) -> TokenPair:
    set_current_user_id(session, user_id)
    access_token = create_access_token(user_id, settings)
    refresh_token, expires_at = create_refresh_token(user_id, settings)
    session.add(
        RefreshToken(
            user_id=user_id,
            token_hash=hash_token(refresh_token),
            expires_at=expires_at,
        )
    )
    session.flush()
    return TokenPair(access_token=access_token, refresh_token=refresh_token)


def authenticate_password(
    session: Session,
    *,
    email: str,
    password: str,
    settings: Settings,
) -> tuple[User, TokenPair]:
    """Authenticate a user by email and password."""
    normalized_email = email.strip().lower()
    user = session.execute(select(User).where(User.email == normalized_email)).scalar_one_or_none()
    if user is None or not user.password_hash or not verify_password(password, user.password_hash):
        raise AppError(
            code="invalid_credentials",
            message="Invalid email or password",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    pair = _issue_token_pair(session, user.id, settings)
    session.commit()
    return user, pair


def authenticate_google_code(
    session: Session,
    *,
    code: str,
    redirect_uri: str | None,
    oauth_client: GoogleOAuthClient,
    settings: Settings,
) -> tuple[User, TokenPair]:
    """Authenticate or provision a user via Google OAuth (minimal identity scopes)."""
    identity = oauth_client.exchange_code(
        code=code,
        redirect_uri=redirect_uri or settings.GOOGLE_REDIRECT_URI,
    )
    if not identity.email_verified:
        raise AppError(
            code="email_not_verified",
            message="Google account email is not verified",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    normalized_email = identity.email.strip().lower()
    user = session.execute(select(User).where(User.google_sub == identity.sub)).scalar_one_or_none()
    if user is None:
        user = session.execute(
            select(User).where(User.email == normalized_email)
        ).scalar_one_or_none()
        if user is not None:
            user.google_sub = identity.sub
        else:
            user = User(
                email=normalized_email,
                google_sub=identity.sub,
                timezone=settings.DEFAULT_TIMEZONE,
                locale=settings.DEFAULT_LOCALE,
                currency=settings.DEFAULT_CURRENCY,
            )
            session.add(user)
            session.flush()

    pair = _issue_token_pair(session, user.id, settings)
    session.commit()
    return user, pair


def rotate_refresh_token(
    session: Session,
    *,
    refresh_token: str,
    settings: Settings,
) -> tuple[uuid.UUID, TokenPair]:
    """Validate and rotate a refresh token, rejecting revoked or expired tokens."""
    payload = decode_token(refresh_token, settings, expected_type="refresh")
    try:
        user_id = uuid.UUID(str(payload["sub"]))
    except ValueError as exc:
        raise AppError(
            code="invalid_token",
            message="Invalid token subject",
            status_code=status.HTTP_401_UNAUTHORIZED,
        ) from exc

    set_current_user_id(session, user_id)
    token_record = session.execute(
        select(RefreshToken).where(
            RefreshToken.user_id == user_id,
            RefreshToken.token_hash == hash_token(refresh_token),
        )
    ).scalar_one_or_none()

    now = datetime.now(UTC)
    if (
        token_record is None
        or token_record.revoked_at is not None
        or token_record.expires_at <= now
    ):
        raise AppError(
            code="invalid_refresh_token",
            message="Refresh token is invalid, expired, or revoked",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    token_record.revoked_at = now
    pair = _issue_token_pair(session, user_id, settings)
    session.commit()
    return user_id, pair
