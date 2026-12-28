"""FastAPI dependencies for authentication, RLS binding, and OAuth clients."""

import uuid

from fastapi import Depends, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from business_agent.config import Settings, get_settings
from business_agent.core.errors import AppError
from business_agent.core.security import decode_token
from business_agent.database import User, UserRepository, get_db, set_current_user_id
from business_agent.services.auth import GoogleOAuthClient, HttpxGoogleOAuthClient

_bearer_scheme = HTTPBearer(auto_error=False)


def get_google_oauth_client(
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> GoogleOAuthClient:
    """Provide the configured Google OAuth client."""
    return HttpxGoogleOAuthClient(settings)


def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> User:
    """Authenticate Bearer JWT, bind PostgreSQL RLS user context, and return User."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AppError(
            code="not_authenticated",
            message="Missing or invalid Bearer token",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    payload = decode_token(credentials.credentials, settings, expected_type="access")
    try:
        user_id = uuid.UUID(str(payload["sub"]))
    except ValueError as exc:
        raise AppError(
            code="invalid_token",
            message="Invalid token subject",
            status_code=status.HTTP_401_UNAUTHORIZED,
        ) from exc

    set_current_user_id(db, user_id)
    user = UserRepository(db, user_id).get_by_id(user_id)
    if user is None:
        raise AppError(
            code="user_not_found",
            message="Authenticated user no longer exists",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    request.state.user_id = user.id
    return user
