"""Deterministic, timezone-safe promise reminder ladder with quiet hours and snooze."""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from business_agent.database import Promise

ReminderStage = Literal["T-24h", "T-2h", "due", "+1d_overdue"]

# Ordered from earliest to most urgent
REMINDER_LADDER: tuple[tuple[ReminderStage, timedelta], ...] = (
    ("T-24h", timedelta(hours=-24)),
    ("T-2h", timedelta(hours=-2)),
    ("due", timedelta(0)),
    ("+1d_overdue", timedelta(hours=24)),
)

ACTIVE_REMINDER_STATUSES: frozenset[str] = frozenset(
    {"confirmed", "in_progress", "blocked", "late"}
)


@dataclass(frozen=True)
class ReminderDispatch:
    """A single due reminder ready to be dispatched."""

    promise_id: uuid.UUID
    user_id: uuid.UUID
    stage: ReminderStage
    due_at: datetime
    idempotency_key: str
    description: str


def parse_hhmm(value: str) -> time:
    """Parse an HH:MM 24-hour string into a datetime.time."""
    parts = value.strip().split(":")
    if len(parts) != 2:
        raise ValueError(f"Invalid HH:MM time string: {value!r}")
    hour = int(parts[0])
    minute = int(parts[1])
    return time(hour=hour, minute=minute)


def is_in_quiet_hours(
    now_utc: datetime,
    *,
    user_timezone: str,
    quiet_start: str,
    quiet_end: str,
) -> bool:
    """Return True if now_utc falls inside the user's local quiet-hours window."""
    if quiet_start == quiet_end:
        return False

    try:
        tz = ZoneInfo(user_timezone)
    except ZoneInfoNotFoundError as exc:
        raise ValueError(f"Unknown timezone: {user_timezone}") from exc

    ref_utc = now_utc.replace(tzinfo=UTC) if now_utc.tzinfo is None else now_utc.astimezone(UTC)
    local_t = ref_utc.astimezone(tz).time().replace(tzinfo=None)

    start_t = parse_hhmm(quiet_start)
    end_t = parse_hhmm(quiet_end)

    if start_t < end_t:
        return start_t <= local_t < end_t
    # Overnight window (e.g. 22:00 -> 07:00)
    return local_t >= start_t or local_t < end_t


def build_idempotency_key(promise_id: uuid.UUID, stage: ReminderStage, due_at: datetime) -> str:
    """Build an idempotent key scoped to promise, stage, and normalized due_at."""
    due_utc = due_at.replace(tzinfo=UTC) if due_at.tzinfo is None else due_at.astimezone(UTC)
    return f"reminder:{promise_id}:{stage}:{due_utc.isoformat()}"


def _is_snoozed(promise: Promise, now_utc: datetime) -> bool:
    state = promise.reminder_state or {}
    snoozed_raw = state.get("snoozed_until")
    if not isinstance(snoozed_raw, str) or not snoozed_raw:
        return False
    try:
        snoozed_dt = datetime.fromisoformat(snoozed_raw)
    except ValueError:
        return False
    snoozed_utc = (
        snoozed_dt.replace(tzinfo=UTC) if snoozed_dt.tzinfo is None else snoozed_dt.astimezone(UTC)
    )
    return now_utc < snoozed_utc


def evaluate_due_reminders(
    promises: Sequence[Promise],
    *,
    now_utc: datetime,
    user_timezone: str,
    quiet_start: str,
    quiet_end: str,
) -> list[ReminderDispatch]:
    """Evaluate which promises should trigger a reminder at now_utc."""
    ref_utc = now_utc.replace(tzinfo=UTC) if now_utc.tzinfo is None else now_utc.astimezone(UTC)
    if is_in_quiet_hours(
        ref_utc,
        user_timezone=user_timezone,
        quiet_start=quiet_start,
        quiet_end=quiet_end,
    ):
        return []

    dispatches: list[ReminderDispatch] = []
    for promise in promises:
        if promise.status not in ACTIVE_REMINDER_STATUSES or promise.due_at is None:
            continue
        if _is_snoozed(promise, ref_utc):
            continue

        due_utc = (
            promise.due_at.replace(tzinfo=UTC)
            if promise.due_at.tzinfo is None
            else promise.due_at.astimezone(UTC)
        )
        sent_keys = set((promise.reminder_state or {}).get("sent_keys", []))

        # Pick the highest reached stage so an offline period doesn't burst all prior stages
        reached_stage: ReminderStage | None = None
        for stage, offset in REMINDER_LADDER:
            if ref_utc >= due_utc + offset:
                reached_stage = stage

        if reached_stage is None:
            continue

        idem_key = build_idempotency_key(promise.id, reached_stage, due_utc)
        if idem_key in sent_keys:
            continue

        dispatches.append(
            ReminderDispatch(
                promise_id=promise.id,
                user_id=promise.user_id,
                stage=reached_stage,
                due_at=due_utc,
                idempotency_key=idem_key,
                description=promise.description,
            )
        )

    return dispatches
