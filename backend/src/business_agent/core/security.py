"""Password hashing and JWT access/refresh token utilities."""

import hashlib
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

import jwt
from fastapi import status
from pwdlib import PasswordHash

from business_agent.config import Settings
from business_agent.core.errors import AppError

_password_hasher = PasswordHash.recommended()


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored Argon2id hash."""
    return _password_hasher.verify(password, password_hash)


def hash_token(token: str) -> str:
    """Return SHA-256 hex digest of an opaque or JWT token for storage."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_access_token(user_id: uuid.UUID, settings: Settings) -> str:
    """Create a signed short-lived JWT access token."""
    now = datetime.now(UTC)
    exp = now + timedelta(minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
        "jti": uuid.uuid4().hex,
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def create_refresh_token(user_id: uuid.UUID, settings: Settings) -> tuple[str, datetime]:
    """Create a signed JWT refresh token and return (token, expires_at)."""
    now = datetime.now(UTC)
    exp = now + timedelta(days=settings.JWT_REFRESH_TOKEN_EXPIRE_DAYS)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "type": "refresh",
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
        "jti": uuid.uuid4().hex,
    }
    token = jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)
    return token, exp


def decode_token(
    token: str,
    settings: Settings,
    *,
    expected_type: Literal["access", "refresh"],
) -> dict[str, Any]:
    """Decode and validate a JWT token, raising AppError(401) on failure."""
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET,
            algorithms=[settings.JWT_ALGORITHM],
        )
    except jwt.ExpiredSignatureError as exc:
        raise AppError(
            code="token_expired",
            message="Authentication token has expired",
            status_code=status.HTTP_401_UNAUTHORIZED,
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise AppError(
            code="invalid_token",
            message="Invalid authentication token",
            status_code=status.HTTP_401_UNAUTHORIZED,
        ) from exc

    if payload.get("type") != expected_type or not payload.get("sub"):
        raise AppError(
            code="invalid_token",
            message="Invalid token type or subject",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    return payload
