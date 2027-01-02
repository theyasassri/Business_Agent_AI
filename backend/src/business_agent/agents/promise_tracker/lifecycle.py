"""Promise lifecycle service: creation, hybrid deduplication, confirmation, transitions, snooze."""

import math
import re
import uuid
from collections.abc import Sequence
from datetime import UTC, datetime
from difflib import SequenceMatcher
from typing import cast

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from business_agent.agents.promise_tracker.state_machine import (
    STATUS_EVENT_MAP,
    TERMINAL_STATUSES,
    BallInCourt,
    PromiseStatus,
    validate_transition,
)
from business_agent.core.errors import AppError
from business_agent.database import (
    Promise,
    PromiseEvent,
    PromiseEventRepository,
    PromiseRepository,
    set_current_user_id,
)
from business_agent.memory.embeddings import EmbeddingProvider
from business_agent.schemas import PromiseCandidate

_NORM_RE = re.compile(r"\w+", re.UNICODE)


def _normalize_text(text: str) -> str:
    return " ".join(_NORM_RE.findall(text.lower()))


def _fuzzy_similarity(text_a: str, text_b: str) -> float:
    norm_a = _normalize_text(text_a)
    norm_b = _normalize_text(text_b)
    if not norm_a or not norm_b:
        return 0.0
    seq_ratio = SequenceMatcher(None, norm_a, norm_b).ratio()
    tokens_a = set(norm_a.split())
    tokens_b = set(norm_b.split())
    jaccard = len(tokens_a & tokens_b) / len(tokens_a | tokens_b)
    return 0.6 * seq_ratio + 0.4 * jaccard


def _cosine_similarity(vec_a: Sequence[float], vec_b: Sequence[float]) -> float:
    dot = sum(a * b for a, b in zip(vec_a, vec_b, strict=True))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


def find_duplicate_promise(
    candidate: PromiseCandidate,
    existing: Sequence[Promise],
    *,
    embedder: EmbeddingProvider | None = None,
    fuzzy_threshold: float = 0.82,
    embedding_threshold: float = 0.88,
) -> Promise | None:
    """Return an active duplicate Promise if fuzzy or embedding similarity exceeds threshold."""
    active = [
        p for p in existing if p.status not in TERMINAL_STATUSES and p.owner == candidate.owner
    ]
    if not active:
        return None

    # 1. Fast fuzzy check
    best_fuzzy: tuple[float, Promise | None] = (0.0, None)
    for item in active:
        score = _fuzzy_similarity(candidate.description, item.description)
        if score > best_fuzzy[0]:
            best_fuzzy = (score, item)
    if best_fuzzy[1] is not None and best_fuzzy[0] >= fuzzy_threshold:
        return best_fuzzy[1]

    # 2. Embedding cosine similarity check
    if embedder is not None:
        vectors = embedder.embed(
            [candidate.description, *[item.description for item in active]],
            role="passage",
        )
        if len(vectors) == len(active) + 1:
            cand_vec = vectors[0]
            best_emb: tuple[float, Promise | None] = (0.0, None)
            for item, vec in zip(active, vectors[1:], strict=True):
                sim = _cosine_similarity(cand_vec, vec)
                if sim > best_emb[0]:
                    best_emb = (sim, item)
            if best_emb[1] is not None and best_emb[0] >= embedding_threshold:
                return best_emb[1]

    return None


class PromiseLifecycleService:
    """Manages promise persistence, deduplication, confirmation, transitions, and snooze."""

    def __init__(self, embedder: EmbeddingProvider | None = None) -> None:
        self.embedder = embedder

    def create_from_candidate(
        self,
        session: Session,
        *,
        user_id: uuid.UUID,
        candidate: PromiseCandidate,
        contact_id: uuid.UUID | None = None,
        deal_id: uuid.UUID | None = None,
        meeting_id: uuid.UUID | None = None,
        evidence_source_id: uuid.UUID | None = None,
        auto_confirm: bool = False,
    ) -> tuple[Promise, bool]:
        """Persist a new promise (or return existing duplicate). Returns (promise, deduplicated)."""
        repo = PromiseRepository(session, user_id)
        event_repo = PromiseEventRepository(session, user_id)
        existing = repo.list_all()

        duplicate = find_duplicate_promise(candidate, existing, embedder=self.embedder)
        if duplicate is not None:
            event_repo.add(
                PromiseEvent(
                    user_id=user_id,
                    promise_id=duplicate.id,
                    event_type="deduped",
                    from_status=duplicate.status,
                    to_status=duplicate.status,
                    actor="system",
                    metadata_json={"duplicate_quote": candidate.evidence_quote},
                )
            )
            session.flush()
            return duplicate, True

        initial_status: PromiseStatus = "confirmed" if auto_confirm else "candidate"
        now = datetime.now(UTC)
        promise = Promise(
            user_id=user_id,
            meeting_id=meeting_id,
            deal_id=deal_id,
            contact_id=contact_id,
            owner=candidate.owner,
            description=candidate.description,
            category=candidate.category,
            strength=candidate.strength,
            promised_at=now,
            due_at=candidate.due_at,
            status=initial_status,
            ball_in_court="ME" if candidate.owner == "me" else "CLIENT",
            evidence_quote=candidate.evidence_quote,
            evidence_source_id=evidence_source_id,
            confidence=candidate.confidence,
        )
        repo.add(promise)
        event_repo.add(
            PromiseEvent(
                user_id=user_id,
                promise_id=promise.id,
                event_type="created",
                from_status=None,
                to_status=initial_status,
                actor="user" if auto_confirm else "system",
                metadata_json={"strength": candidate.strength, "category": candidate.category},
            )
        )
        session.flush()
        return promise, False

    def confirm_candidate(
        self,
        session: Session,
        *,
        user_id: uuid.UUID,
        promise_id: uuid.UUID,
        description: str | None = None,
        due_at: datetime | None = None,
    ) -> Promise:
        """Confirm a candidate promise, optionally applying user edits."""
        promise = self._get_or_404(session, user_id=user_id, promise_id=promise_id)
        if description is not None:
            promise.description = description
        if due_at is not None:
            promise.due_at = due_at
        return self.transition_status(
            session,
            user_id=user_id,
            promise_id=promise_id,
            to_status="confirmed",
            actor="user",
        )

    def transition_status(
        self,
        session: Session,
        *,
        user_id: uuid.UUID,
        promise_id: uuid.UUID,
        to_status: PromiseStatus,
        ball_in_court: BallInCourt | None = None,
        actor: str = "user",
        note: str | None = None,
    ) -> Promise:
        """Transition a promise to a new status after validating the state machine."""
        promise = self._get_or_404(session, user_id=user_id, promise_id=promise_id)
        from_status = cast(PromiseStatus, promise.status)
        validate_transition(from_status, to_status)

        promise.status = to_status
        if to_status == "done":
            promise.completed_at = datetime.now(UTC)
        if ball_in_court is not None:
            promise.ball_in_court = ball_in_court
        elif from_status == "blocked" and to_status in {"in_progress", "confirmed"}:
            promise.ball_in_court = "ME" if promise.owner == "me" else "CLIENT"

        event_type = (
            "unblocked"
            if from_status == "blocked" and to_status in {"in_progress", "confirmed"}
            else STATUS_EVENT_MAP[to_status]
        )
        PromiseEventRepository(session, user_id).add(
            PromiseEvent(
                user_id=user_id,
                promise_id=promise.id,
                event_type=event_type,
                from_status=from_status,
                to_status=to_status,
                actor=actor,
                metadata_json={"note": note} if note else None,
            )
        )
        session.flush()
        return promise

    def snooze(
        self,
        session: Session,
        *,
        user_id: uuid.UUID,
        promise_id: uuid.UUID,
        new_due_at: datetime,
        actor: str = "user",
    ) -> Promise:
        """Postpone a non-terminal promise's due_at and record a snoozed event."""
        promise = self._get_or_404(session, user_id=user_id, promise_id=promise_id)
        if promise.status in TERMINAL_STATUSES:
            raise AppError(
                code="promise_terminal",
                message=f"Cannot snooze promise in terminal status '{promise.status}'",
                status_code=status.HTTP_409_CONFLICT,
            )

        previous_due = promise.due_at.isoformat() if promise.due_at else None
        promise.due_at = new_due_at
        state = dict(promise.reminder_state or {})
        state["snoozed_until"] = new_due_at.isoformat()
        state["snooze_count"] = int(state.get("snooze_count", 0)) + 1
        promise.reminder_state = state

        PromiseEventRepository(session, user_id).add(
            PromiseEvent(
                user_id=user_id,
                promise_id=promise.id,
                event_type="snoozed",
                from_status=promise.status,
                to_status=promise.status,
                actor=actor,
                metadata_json={
                    "previous_due_at": previous_due,
                    "new_due_at": new_due_at.isoformat(),
                },
            )
        )
        session.flush()
        return promise

    def list_events(
        self,
        session: Session,
        *,
        user_id: uuid.UUID,
        promise_id: uuid.UUID,
    ) -> list[PromiseEvent]:
        """Return chronological lifecycle events for a promise."""
        set_current_user_id(session, user_id)
        stmt = (
            select(PromiseEvent)
            .where(PromiseEvent.user_id == user_id, PromiseEvent.promise_id == promise_id)
            .order_by(PromiseEvent.at.asc())
        )
        return list(session.execute(stmt).scalars().all())

    @staticmethod
    def _get_or_404(
        session: Session,
        *,
        user_id: uuid.UUID,
        promise_id: uuid.UUID,
    ) -> Promise:
        promise = PromiseRepository(session, user_id).get_by_id(promise_id)
        if promise is None:
            raise AppError(
                code="promise_not_found",
                message="Promise not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        return promise
