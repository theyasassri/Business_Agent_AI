"""Tests for P0.5 Auth: JWT + refresh rotation, Google OAuth, /me export/delete, audit log."""

import os
import uuid
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from business_agent.api.deps import get_google_oauth_client
from business_agent.config import Settings, get_settings
from business_agent.core.errors import AppError
from business_agent.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from business_agent.database import AuditLog, User, get_db, set_current_user_id
from business_agent.main import create_app
from business_agent.services.auth import GoogleIdentity, GoogleOAuthClient


class _FakeGoogleOAuthClient(GoogleOAuthClient):
    def __init__(self, identity: GoogleIdentity) -> None:
        self.identity = identity
        self.calls: list[tuple[str, str]] = []

    def exchange_code(self, code: str, redirect_uri: str) -> GoogleIdentity:
        self.calls.append((code, redirect_uri))
        return self.identity


def _get_test_db_url() -> str:
    return os.environ.get("TEST_DATABASE_URL") or get_settings().DATABASE_URL


def _build_test_client(
    session_factory: sessionmaker[Session],
    fake_google: _FakeGoogleOAuthClient | None = None,
) -> TestClient:
    settings = Settings(
        ENV="test",
        JWT_SECRET="test-only-super-secret-jwt-key-32-bytes",
        RATE_LIMIT_ENABLED=False,
    )
    app = create_app(settings=settings)

    def _override_db() -> Generator[Session, None, None]:
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_settings] = lambda: settings
    if fake_google is not None:
        app.dependency_overrides[get_google_oauth_client] = lambda: fake_google

    # Point AuditLogMiddleware at the same test engine/session_factory
    for mw in app.user_middleware:
        if mw.cls.__name__ == "AuditLogMiddleware":
            mw.kwargs["session_factory"] = session_factory

    return TestClient(app)


def test_password_hashing_and_jwt_validation() -> None:
    """Password hashing and JWT access/refresh token type validation work offline."""
    hashed = hash_password("my-secret-pass")
    assert verify_password("my-secret-pass", hashed) is True
    assert verify_password("wrong-pass", hashed) is False

    settings = Settings(ENV="test", JWT_SECRET="unit-test-secret-key-32-bytes-long")
    uid = uuid.uuid4()
    access = create_access_token(uid, settings)
    refresh, _ = create_refresh_token(uid, settings)

    assert decode_token(access, settings, expected_type="access")["sub"] == str(uid)
    assert decode_token(refresh, settings, expected_type="refresh")["sub"] == str(uid)

    with pytest.raises(AppError) as exc_info:
        decode_token(access, settings, expected_type="refresh")
    assert exc_info.value.status_code == 401


def test_password_login_refresh_export_audit_and_delete() -> None:
    """Full auth lifecycle: password login -> refresh rotation -> /me/export -> audit -> delete."""
    engine = create_engine(_get_test_db_url(), pool_pre_ping=True)
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except OperationalError as exc:
        pytest.skip(f"PostgreSQL test database not reachable: {exc}")

    session_factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    email = f"auth-{uuid.uuid4().hex[:8]}@example.com"
    password = "CorrectHorseBatteryStaple!"
    user_id: uuid.UUID | None = None

    try:
        with session_factory() as db:
            user = User(email=email, password_hash=hash_password(password))
            db.add(user)
            db.commit()
            user_id = user.id

        client = _build_test_client(session_factory)

        # Wrong password rejected
        bad_login = client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "wrong-password"},
        )
        assert bad_login.status_code == 401
        assert bad_login.json()["error"]["code"] == "invalid_credentials"

        # Valid login returns access + refresh tokens
        login_resp = client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": password},
            headers={"X-Trace-Id": "trace-login-1"},
        )
        assert login_resp.status_code == 200
        tokens = login_resp.json()
        assert tokens["token_type"] == "bearer"
        access_1 = tokens["access_token"]
        refresh_1 = tokens["refresh_token"]

        # Unauthenticated /me/export rejected
        assert client.get("/api/v1/me/export").status_code == 401

        # Refresh token rotation issues new tokens and revokes old refresh token
        refresh_resp = client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": refresh_1},
            headers={"X-Trace-Id": "trace-refresh-1"},
        )
        assert refresh_resp.status_code == 200
        access_2 = refresh_resp.json()["access_token"]
        refresh_2 = refresh_resp.json()["refresh_token"]
        assert refresh_2 != refresh_1

        # Reusing revoked refresh token fails
        reuse_resp = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_1})
        assert reuse_resp.status_code == 401
        assert reuse_resp.json()["error"]["code"] == "invalid_refresh_token"

        # /me/export returns user data and audit_log entries recorded by AuditLogMiddleware
        export_resp = client.get(
            "/api/v1/me/export",
            headers={
                "Authorization": f"Bearer {access_2}",
                "X-Trace-Id": "trace-export-1",
            },
        )
        assert export_resp.status_code == 200
        exported = export_resp.json()
        assert exported["user"]["email"] == email
        assert exported["user"]["currency"] == "LKR"

        # Verify audit_log rows were written with trace_ids
        with session_factory() as db:
            set_current_user_id(db, user_id)
            audits = db.execute(select(AuditLog).where(AuditLog.user_id == user_id)).scalars().all()
            actions = {a.action for a in audits}
            traces = {a.trace_id for a in audits}
            assert "POST /api/v1/auth/login" in actions
            assert "POST /api/v1/auth/refresh" in actions
            assert "GET /api/v1/me/export" in actions
            assert {"trace-login-1", "trace-refresh-1", "trace-export-1"}.issubset(traces)

        # DELETE /me removes user and cascades
        del_resp = client.delete(
            "/api/v1/me",
            headers={"Authorization": f"Bearer {access_2}"},
        )
        assert del_resp.status_code == 204
        assert (
            client.get(
                "/api/v1/me/export",
                headers={"Authorization": f"Bearer {access_1}"},
            ).status_code
            == 401
        )
        user_id = None
    finally:
        if user_id is not None:
            with session_factory() as db:
                set_current_user_id(db, user_id)
                existing = db.get(User, user_id)
                if existing is not None:
                    db.delete(existing)
                    db.commit()


def test_google_oauth_callback_minimal_identity_flow() -> None:
    """Google OAuth callback provisions user with identity fields and issues tokens."""
    engine = create_engine(_get_test_db_url(), pool_pre_ping=True)
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except OperationalError as exc:
        pytest.skip(f"PostgreSQL test database not reachable: {exc}")

    session_factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    email = f"oauth-{uuid.uuid4().hex[:8]}@example.com"
    fake_google = _FakeGoogleOAuthClient(
        GoogleIdentity(sub=f"google-sub-{uuid.uuid4().hex[:8]}", email=email, email_verified=True)
    )
    client = _build_test_client(session_factory, fake_google=fake_google)

    resp = client.post(
        "/api/v1/auth/google/callback",
        json={"code": "fake-auth-code"},
    )
    assert resp.status_code == 200
    access_token = resp.json()["access_token"]
    assert fake_google.calls == [
        ("fake-auth-code", "http://localhost:8000/api/v1/auth/google/callback")
    ]

    export_resp = client.get(
        "/api/v1/me/export",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    assert export_resp.status_code == 200
    assert export_resp.json()["user"]["email"] == email

    # Cleanup via DELETE /me
    assert (
        client.delete("/api/v1/me", headers={"Authorization": f"Bearer {access_token}"}).status_code
        == 204
    )
