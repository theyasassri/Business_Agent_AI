"""Promise lifecycle state machine with explicit legal transitions."""

from typing import Literal

from fastapi import status

from business_agent.core.errors import AppError

PromiseStatus = Literal[
    "candidate",
    "confirmed",
    "in_progress",
    "blocked",
    "done",
    "late",
    "cancelled",
]

BallInCourt = Literal["ME", "CLIENT", "THIRD_PARTY"]

TERMINAL_STATUSES: frozenset[PromiseStatus] = frozenset({"done", "cancelled"})

ALLOWED_TRANSITIONS: dict[PromiseStatus, frozenset[PromiseStatus]] = {
    "candidate": frozenset({"confirmed", "cancelled"}),
    "confirmed": frozenset({"in_progress", "blocked", "done", "late", "cancelled"}),
    "in_progress": frozenset({"blocked", "done", "late", "cancelled"}),
    "blocked": frozenset({"in_progress", "confirmed", "done", "late", "cancelled"}),
    "late": frozenset({"done", "blocked", "in_progress", "cancelled"}),
    "done": frozenset(),
    "cancelled": frozenset(),
}

STATUS_EVENT_MAP: dict[PromiseStatus, str] = {
    "confirmed": "confirmed",
    "in_progress": "started",
    "blocked": "blocked",
    "done": "completed",
    "late": "marked_late",
    "cancelled": "cancelled",
}


def validate_transition(from_status: PromiseStatus, to_status: PromiseStatus) -> None:
    """Ensure transitioning from from_status to to_status is legal."""
    allowed = ALLOWED_TRANSITIONS.get(from_status, frozenset())
    if to_status not in allowed:
        raise AppError(
            code="invalid_promise_transition",
            message=f"Cannot transition promise from '{from_status}' to '{to_status}'",
            status_code=status.HTTP_409_CONFLICT,
            details={
                "from_status": from_status,
                "to_status": to_status,
                "allowed": sorted(allowed),
            },
        )
