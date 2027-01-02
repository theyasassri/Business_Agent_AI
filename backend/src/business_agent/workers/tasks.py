"""Idempotent Celery worker tasks for promise reminders."""

import logging
import uuid
from collections.abc import Callable
from datetime import UTC, datetime

from redis import Redis
from sqlalchemy import select
from sqlalchemy.orm import Session

from business_agent.agents.promise_tracker import (
    ReminderDispatch,
    evaluate_due_reminders,
)
from business_agent.config import Settings, get_settings
from business_agent.database import (
    Promise,
    PromiseEvent,
    PromiseEventRepository,
    PromiseRepository,
    User,
    get_session_factory,
    set_current_user_id,
)
from business_agent.workers.celery_app import celery_app

logger = logging.getLogger(__name__)

ReminderNotifier = Callable[[ReminderDispatch], None]


def _acquire_idempotency_lock(redis_client: Redis, key: str, ttl_seconds: int = 86400) -> bool:
    """Acquire an idempotent Redis lock; return False if already processed."""
    lock_key = f"lock:{key}"
    return bool(redis_client.set(lock_key, "1", nx=True, ex=ttl_seconds))


def _record_reminder_sent(
    session: Session,
    *,
    promise: Promise,
    dispatch: ReminderDispatch,
) -> None:
    state = dict(promise.reminder_state or {})
    sent_keys = list(state.get("sent_keys", []))
    if dispatch.idempotency_key not in sent_keys:
        sent_keys.append(dispatch.idempotency_key)
    state["sent_keys"] = sent_keys
    state["last_stage"] = dispatch.stage
    state["last_sent_at"] = datetime.now(UTC).isoformat()
    promise.reminder_state = state

    PromiseEventRepository(session, dispatch.user_id).add(
        PromiseEvent(
            user_id=dispatch.user_id,
            promise_id=dispatch.promise_id,
            event_type="reminder_sent",
            from_status=promise.status,
            to_status=promise.status,
            actor="system",
            metadata_json={
                "stage": dispatch.stage,
                "idempotency_key": dispatch.idempotency_key,
            },
        )
    )


def scan_and_dispatch_reminders(
    session_factory: Callable[[], Session] | None = None,
    *,
    redis_client: Redis | None = None,
    settings: Settings | None = None,
    now_utc: datetime | None = None,
    notifier: ReminderNotifier | None = None,
    user_ids: list[uuid.UUID] | None = None,
) -> list[ReminderDispatch]:
    """Scan active promises and idempotently dispatch due reminders."""
    resolved_settings = settings or get_settings()
    factory = session_factory or get_session_factory()
    client = redis_client or Redis.from_url(resolved_settings.REDIS_URL, decode_responses=True)
    ref_now = now_utc or datetime.now(UTC)
    dispatched: list[ReminderDispatch] = []

    with factory() as session:
        if user_ids is not None:
            users = [
                User(
                    id=uid,
                    email="",
                    timezone=resolved_settings.DEFAULT_TIMEZONE,
                )
                for uid in user_ids
            ]
            # Load real user timezones when available
            loaded_users: list[User] = []
            for uid in user_ids:
                set_current_user_id(session, uid)
                found = session.get(User, uid)
                if found is not None:
                    loaded_users.append(found)
            users = loaded_users
        else:
            users = list(session.execute(select(User)).scalars().all())

        for user in users:
            set_current_user_id(session, user.id)
            promises = PromiseRepository(session, user.id).list_all()
            due_items = evaluate_due_reminders(
                promises,
                now_utc=ref_now,
                user_timezone=user.timezone or resolved_settings.DEFAULT_TIMEZONE,
                quiet_start=resolved_settings.QUIET_HOURS_START,
                quiet_end=resolved_settings.QUIET_HOURS_END,
            )
            promise_by_id = {p.id: p for p in promises}
            for item in due_items:
                if not _acquire_idempotency_lock(client, item.idempotency_key):
                    continue
                if notifier is not None:
                    notifier(item)
                promise = promise_by_id[item.promise_id]
                _record_reminder_sent(session, promise=promise, dispatch=item)
                dispatched.append(item)

        session.commit()

    return dispatched


@celery_app.task(  # type: ignore[untyped-decorator]
    name="business_agent.workers.tasks.scan_due_reminders_task",
    autoretry_for=(Exception,),
    retry_backoff=True,
    max_retries=3,
)
def scan_due_reminders_task() -> int:
    """Periodic Celery Beat task scanning and dispatching due promise reminders."""
    dispatched = scan_and_dispatch_reminders()
    logger.info("Reminder scan completed", extra={"dispatched_count": len(dispatched)})
    return len(dispatched)
