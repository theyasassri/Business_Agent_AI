"""Tests for P1.5 Reminder scheduler: ladder, quiet hours, snooze, timezone, and idempotency."""

import os
import uuid
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from redis import Redis
from redis.exceptions import RedisError
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker

from business_agent.agents.promise_tracker import (
    PromiseLifecycleService,
    ReminderDispatch,
    build_idempotency_key,
    evaluate_due_reminders,
    is_in_quiet_hours,
)
from business_agent.config import Settings, get_settings
from business_agent.database import Promise, User, set_current_user_id
from business_agent.workers import celery_app, scan_and_dispatch_reminders


def test_quiet_hours_timezone_conversion() -> None:
    """Quiet hours evaluate in the user's local timezone (e.g. Asia/Colombo +05:30)."""
    # 17:00 UTC == 22:30 Asia/Colombo (inside 22:00-07:00 quiet hours)
    utc_late = datetime(2027, 1, 2, 17, 0, tzinfo=UTC)
    assert (
        is_in_quiet_hours(
            utc_late,
            user_timezone="Asia/Colombo",
            quiet_start="22:00",
            quiet_end="07:00",
        )
        is True
    )
    assert (
        is_in_quiet_hours(
            utc_late,
            user_timezone="UTC",
            quiet_start="22:00",
            quiet_end="07:00",
        )
        is False
    )

    # 04:00 UTC == 09:30 Asia/Colombo (outside 22:00-07:00 quiet hours)
    utc_morning = datetime(2027, 1, 2, 4, 0, tzinfo=UTC)
    assert (
        is_in_quiet_hours(
            utc_morning,
            user_timezone="Asia/Colombo",
            quiet_start="22:00",
            quiet_end="07:00",
        )
        is False
    )


def test_reminder_ladder_snooze_and_idempotent_keys() -> None:
    """Ladder fires T-24h, T-2h, due, +1d_overdue, respects snooze, and deduplicates keys."""
    uid = uuid.uuid4()
    pid = uuid.uuid4()
    # Due at 2027-01-05 15:00 Asia/Colombo (09:30 UTC)
    due = datetime(2027, 1, 5, 15, 0, tzinfo=ZoneInfo("Asia/Colombo")).astimezone(UTC)

    promise = Promise(
        id=pid,
        user_id=uid,
        owner="me",
        description="Send final quote",
        status="confirmed",
        due_at=due,
        reminder_state={},
    )

    # Too early (T-30h) -> nothing
    assert (
        evaluate_due_reminders(
            [promise],
            now_utc=due - timedelta(hours=30),
            user_timezone="Asia/Colombo",
            quiet_start="22:00",
            quiet_end="07:00",
        )
        == []
    )

    # T-23h (16:00 Colombo) -> T-24h stage fires
    d1 = evaluate_due_reminders(
        [promise],
        now_utc=due - timedelta(hours=23),
        user_timezone="Asia/Colombo",
        quiet_start="22:00",
        quiet_end="07:00",
    )
    assert len(d1) == 1
    assert d1[0].stage == "T-24h"

    # Once marked sent, same stage does NOT fire again
    promise.reminder_state = {"sent_keys": [d1[0].idempotency_key]}
    assert (
        evaluate_due_reminders(
            [promise],
            now_utc=due - timedelta(hours=22),
            user_timezone="Asia/Colombo",
            quiet_start="22:00",
            quiet_end="07:00",
        )
        == []
    )

    # T-1h -> T-2h stage fires
    d2 = evaluate_due_reminders(
        [promise],
        now_utc=due - timedelta(hours=1),
        user_timezone="Asia/Colombo",
        quiet_start="22:00",
        quiet_end="07:00",
    )
    assert len(d2) == 1
    assert d2[0].stage == "T-2h"

    # Due (+10m) -> due stage fires
    d3 = evaluate_due_reminders(
        [promise],
        now_utc=due + timedelta(minutes=10),
        user_timezone="Asia/Colombo",
        quiet_start="22:00",
        quiet_end="07:00",
    )
    assert len(d3) == 1
    assert d3[0].stage == "due"

    # +25h -> +1d_overdue fires
    d4 = evaluate_due_reminders(
        [promise],
        now_utc=due + timedelta(hours=25),
        user_timezone="Asia/Colombo",
        quiet_start="22:00",
        quiet_end="07:00",
    )
    assert len(d4) == 1
    assert d4[0].stage == "+1d_overdue"

    # Snoozed until due+30h suppresses reminder at due+25h
    promise.reminder_state = {"snoozed_until": (due + timedelta(hours=30)).isoformat()}
    assert (
        evaluate_due_reminders(
            [promise],
            now_utc=due + timedelta(hours=25),
            user_timezone="Asia/Colombo",
            quiet_start="22:00",
            quiet_end="07:00",
        )
        == []
    )

    # Changing due_at produces a new idempotency key
    assert build_idempotency_key(pid, "T-24h", due) != build_idempotency_key(
        pid, "T-24h", due + timedelta(days=1)
    )


def test_celery_beat_config_and_idempotent_scan_with_postgres_and_redis() -> None:
    """Celery Beat schedule is registered and scan_and_dispatch_reminders is idempotent."""
    assert "scan-promise-reminders" in celery_app.conf.beat_schedule

    db_url = os.environ.get("TEST_DATABASE_URL") or get_settings().DATABASE_URL
    redis_url = os.environ.get("REDIS_URL") or get_settings().REDIS_URL

    engine = create_engine(db_url, pool_pre_ping=True)
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except OperationalError as exc:
        pytest.skip(f"PostgreSQL test database not reachable: {exc}")

    redis_client = Redis.from_url(redis_url, decode_responses=True)
    try:
        redis_client.ping()
    except RedisError as exc:
        pytest.skip(f"Redis not reachable: {exc}")

    session_factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    settings = Settings(
        ENV="test",
        QUIET_HOURS_START="00:00",
        QUIET_HOURS_END="00:00",
    )

    user_id = uuid.uuid4()
    due_at = datetime(2027, 1, 10, 10, 0, tzinfo=UTC)
    sent_items: list[ReminderDispatch] = []
    lock_key_to_clean: str | None = None

    try:
        with session_factory() as db:
            db.add(
                User(
                    id=user_id,
                    email=f"rem-{user_id.hex[:8]}@example.com",
                    timezone="Asia/Colombo",
                )
            )
            db.flush()
            promise = Promise(
                user_id=user_id,
                owner="me",
                description="Follow up on LKR invoice",
                status="confirmed",
                due_at=due_at,
            )
            db.add(promise)
            db.commit()
            lock_key_to_clean = f"lock:{build_idempotency_key(promise.id, 'T-2h', due_at)}"

        # First run at T-1h dispatches once
        first = scan_and_dispatch_reminders(
            session_factory,
            redis_client=redis_client,
            settings=settings,
            now_utc=due_at - timedelta(hours=1),
            notifier=sent_items.append,
            user_ids=[user_id],
        )
        assert len(first) == 1
        assert first[0].stage == "T-2h"
        assert len(sent_items) == 1

        # Second run at the same stage is idempotent (0 dispatches)
        second = scan_and_dispatch_reminders(
            session_factory,
            redis_client=redis_client,
            settings=settings,
            now_utc=due_at - timedelta(minutes=30),
            notifier=sent_items.append,
            user_ids=[user_id],
        )
        assert second == []
        assert len(sent_items) == 1

        # Verify promise_events logged reminder_sent
        with session_factory() as db:
            events = PromiseLifecycleService().list_events(
                db, user_id=user_id, promise_id=first[0].promise_id
            )
            assert [e.event_type for e in events] == ["reminder_sent"]
    finally:
        if lock_key_to_clean:
            redis_client.delete(lock_key_to_clean)
        with session_factory() as db:
            set_current_user_id(db, user_id)
            existing = db.get(User, user_id)
            if existing is not None:
                db.delete(existing)
                db.commit()
