"""Tests for P1.4 Promise lifecycle: state machine, dedupe, events, and /promises API."""

import os
import uuid
from collections.abc import Generator
from datetime import UTC, datetime, timedelta
from typing import get_args

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from business_agent.agents.promise_tracker import (
    ALLOWED_TRANSITIONS,
    PromiseLifecycleService,
    PromiseStatus,
    find_duplicate_promise,
    validate_transition,
)
from business_agent.config import Settings, get_settings
from business_agent.core.errors import AppError
from business_agent.core.security import create_access_token
from business_agent.database import Promise, User, get_db, set_current_user_id
from business_agent.main import create_app
from business_agent.memory import DeterministicHashEmbeddingProvider
from business_agent.schemas import PromiseCandidate


def test_state_machine_every_legal_and_illegal_transition() -> None:
    """Verify every (from_status, to_status) pair in the 7-state matrix."""
    all_statuses: tuple[PromiseStatus, ...] = get_args(PromiseStatus)
    assert len(all_statuses) == 7

    for src in all_statuses:
        allowed = ALLOWED_TRANSITIONS[src]
        for dst in all_statuses:
            if dst in allowed:
                validate_transition(src, dst)
            else:
                with pytest.raises(AppError) as exc_info:
                    validate_transition(src, dst)
                assert exc_info.value.code == "invalid_promise_transition"
                assert exc_info.value.status_code == 409


def test_deduplication_fuzzy_and_embedding() -> None:
    """Active same-owner similar promises dedupe; terminal or different-owner do not."""
    embedder = DeterministicHashEmbeddingProvider(dimension=768)
    cand = PromiseCandidate(
        owner="me",
        counterparty="Acme",
        description="Send revised LKR quote to Acme",
        category="quote",
        strength="hard",
        due_text="Friday",
        due_at=None,
        evidence_quote="Send revised LKR quote to Acme",
        evidence_start=0,
        evidence_end=30,
        confidence=0.95,
    )

    # Terminal or opposite-owner promises should NOT match
    done_same = Promise(
        user_id=uuid.uuid4(),
        owner="me",
        description="Send revised LKR quote to Acme",
        status="done",
    )
    them_active = Promise(
        user_id=uuid.uuid4(),
        owner="them",
        description="Send revised LKR quote to Acme",
        status="confirmed",
    )
    assert find_duplicate_promise(cand, [done_same, them_active], embedder=embedder) is None

    # Active similar promise SHOULD match
    active_same = Promise(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        owner="me",
        description="Send the revised LKR quote to Acme",
        status="confirmed",
    )
    assert find_duplicate_promise(cand, [active_same], embedder=embedder) is active_same


def test_promise_lifecycle_service_and_api_with_postgres() -> None:
    """End-to-end candidate -> dedupe -> confirm -> transitions -> snooze -> events."""
    db_url = os.environ.get("TEST_DATABASE_URL") or get_settings().DATABASE_URL
    engine = create_engine(db_url, pool_pre_ping=True)
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except OperationalError as exc:
        pytest.skip(f"PostgreSQL test database not reachable: {exc}")

    session_factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    settings = Settings(
        ENV="test",
        JWT_SECRET="test-only-super-secret-jwt-key-32-bytes",
        EMBEDDING_PROVIDER="mock",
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
    client = TestClient(app)

    user_id = uuid.uuid4()
    try:
        with session_factory() as db:
            db.add(User(id=user_id, email=f"life-{user_id.hex[:8]}@example.com"))
            db.commit()

        token = create_access_token(user_id, settings)
        headers = {"Authorization": f"Bearer {token}"}

        # 1. Create candidate promise
        due_initial = (datetime.now(UTC) + timedelta(days=2)).isoformat()
        create_resp = client.post(
            "/api/v1/promises",
            headers=headers,
            json={
                "owner": "me",
                "description": "Send revised LKR quote to Acme",
                "category": "quote",
                "strength": "hard",
                "due_at": due_initial,
                "auto_confirm": False,
            },
        )
        assert create_resp.status_code == 201
        created = create_resp.json()
        assert created["status"] == "candidate"
        assert created["deduplicated"] is False
        promise_id = uuid.UUID(created["id"])

        # 2. Duplicate creation returns existing promise with deduplicated=True
        dup_resp = client.post(
            "/api/v1/promises",
            headers=headers,
            json={
                "owner": "me",
                "description": "Send the revised LKR quote to Acme",
                "category": "quote",
                "strength": "hard",
                "auto_confirm": False,
            },
        )
        assert dup_resp.status_code == 201
        assert dup_resp.json()["id"] == str(promise_id)
        assert dup_resp.json()["deduplicated"] is True

        # 3. Confirm candidate with edited description
        conf_resp = client.post(
            f"/api/v1/promises/{promise_id}/confirm",
            headers=headers,
            json={"description": "Send revised LKR 150,000 quote to Acme"},
        )
        assert conf_resp.status_code == 200
        assert conf_resp.json()["status"] == "confirmed"
        assert conf_resp.json()["description"] == "Send revised LKR 150,000 quote to Acme"

        # 4. Snooze + transition to blocked(CLIENT) -> done
        snooze_to = (datetime.now(UTC) + timedelta(days=4)).isoformat()
        blk_resp = client.patch(
            f"/api/v1/promises/{promise_id}",
            headers=headers,
            json={"status": "blocked", "ball_in_court": "CLIENT", "snooze_until": snooze_to},
        )
        assert blk_resp.status_code == 200
        assert blk_resp.json()["status"] == "blocked"
        assert blk_resp.json()["ball_in_court"] == "CLIENT"

        done_resp = client.patch(
            f"/api/v1/promises/{promise_id}",
            headers=headers,
            json={"status": "done"},
        )
        assert done_resp.status_code == 200
        assert done_resp.json()["status"] == "done"
        assert done_resp.json()["completed_at"] is not None

        # 5. Illegal transition from terminal 'done' -> 'in_progress' returns 409
        bad_resp = client.patch(
            f"/api/v1/promises/{promise_id}",
            headers=headers,
            json={"status": "in_progress"},
        )
        assert bad_resp.status_code == 409
        assert bad_resp.json()["error"]["code"] == "invalid_promise_transition"

        # 6. Verify promise_events audit trail
        with session_factory() as db:
            events = PromiseLifecycleService().list_events(
                db, user_id=user_id, promise_id=promise_id
            )
            types = [e.event_type for e in events]
            assert types == ["created", "deduped", "confirmed", "blocked", "snoozed", "completed"]
    finally:
        with session_factory() as db:
            set_current_user_id(db, user_id)
            existing = db.get(User, user_id)
            if existing is not None:
                db.delete(existing)
                db.commit()
