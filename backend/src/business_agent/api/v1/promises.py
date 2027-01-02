"""Promise lifecycle endpoints: list, create, confirm, transition status, and snooze."""

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from business_agent.agents.promise_tracker import (
    BallInCourt,
    PromiseLifecycleService,
    PromiseStatus,
)
from business_agent.api.deps import get_current_user
from business_agent.config import Settings, get_settings
from business_agent.database import Promise, PromiseRepository, User, get_db
from business_agent.memory import create_embedding_provider
from business_agent.schemas import (
    CommitmentStrength,
    PromiseCandidate,
    PromiseCategory,
    PromiseOwner,
)

router = APIRouter(prefix="/promises", tags=["promises"])


class CreatePromiseRequest(BaseModel):
    """Manual promise creation request."""

    owner: PromiseOwner = "me"
    counterparty: str | None = None
    description: str = Field(min_length=1)
    category: PromiseCategory = "other"
    strength: CommitmentStrength = "hard"
    due_at: datetime | None = None
    evidence_quote: str | None = None
    auto_confirm: bool = True


class ConfirmPromiseRequest(BaseModel):
    """Optional edits applied when confirming a candidate promise."""

    description: str | None = None
    due_at: datetime | None = None


class UpdatePromiseRequest(BaseModel):
    """Status transition and/or snooze update."""

    status: PromiseStatus | None = None
    ball_in_court: BallInCourt | None = None
    snooze_until: datetime | None = None
    note: str | None = None


class PromiseResponse(BaseModel):
    """Serialized promise record."""

    id: uuid.UUID
    owner: str
    description: str
    category: str | None
    strength: str | None
    status: str
    ball_in_court: str
    due_at: datetime | None
    completed_at: datetime | None
    evidence_quote: str | None
    deduplicated: bool = False


def _to_response(promise: Promise, *, deduplicated: bool = False) -> PromiseResponse:
    return PromiseResponse(
        id=promise.id,
        owner=promise.owner,
        description=promise.description,
        category=promise.category,
        strength=promise.strength,
        status=promise.status,
        ball_in_court=promise.ball_in_court,
        due_at=promise.due_at,
        completed_at=promise.completed_at,
        evidence_quote=promise.evidence_quote,
        deduplicated=deduplicated,
    )


def _get_lifecycle_service(settings: Settings) -> PromiseLifecycleService:
    embedder = (
        create_embedding_provider(settings) if settings.EMBEDDING_PROVIDER == "mock" else None
    )
    return PromiseLifecycleService(embedder=embedder)


@router.get("", response_model=list[PromiseResponse])
def list_promises(
    current_user: User = Depends(get_current_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> list[PromiseResponse]:
    """List all promises belonging to the authenticated user."""
    rows = PromiseRepository(db, current_user.id).list_all()
    return [_to_response(row) for row in rows]


@router.post("", response_model=PromiseResponse, status_code=status.HTTP_201_CREATED)
def create_promise(
    body: CreatePromiseRequest,
    current_user: User = Depends(get_current_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> PromiseResponse:
    """Create (or deduplicate) a promise for the authenticated user."""
    quote = body.evidence_quote or body.description
    candidate = PromiseCandidate(
        owner=body.owner,
        counterparty=body.counterparty,
        description=body.description,
        category=body.category,
        strength=body.strength,
        due_text=None,
        due_at=body.due_at,
        evidence_quote=quote,
        evidence_start=0,
        evidence_end=len(quote),
        confidence=1.0,
    )
    service = _get_lifecycle_service(settings)
    promise, deduped = service.create_from_candidate(
        db,
        user_id=current_user.id,
        candidate=candidate,
        auto_confirm=body.auto_confirm,
    )
    db.commit()
    return _to_response(promise, deduplicated=deduped)


@router.post("/{promise_id}/confirm", response_model=PromiseResponse)
def confirm_promise(
    promise_id: uuid.UUID,
    body: ConfirmPromiseRequest | None = None,
    current_user: User = Depends(get_current_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> PromiseResponse:
    """Confirm a candidate promise."""
    service = _get_lifecycle_service(settings)
    promise = service.confirm_candidate(
        db,
        user_id=current_user.id,
        promise_id=promise_id,
        description=body.description if body else None,
        due_at=body.due_at if body else None,
    )
    db.commit()
    return _to_response(promise)


@router.patch("/{promise_id}", response_model=PromiseResponse)
def update_promise(
    promise_id: uuid.UUID,
    body: UpdatePromiseRequest,
    current_user: User = Depends(get_current_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> PromiseResponse:
    """Transition promise status and/or snooze due_at."""
    service = _get_lifecycle_service(settings)
    promise: Promise | None = None
    if body.status is not None:
        promise = service.transition_status(
            db,
            user_id=current_user.id,
            promise_id=promise_id,
            to_status=body.status,
            ball_in_court=body.ball_in_court,
            note=body.note,
        )
    if body.snooze_until is not None:
        promise = service.snooze(
            db,
            user_id=current_user.id,
            promise_id=promise_id,
            new_due_at=body.snooze_until,
        )
    if promise is None:
        promise = PromiseLifecycleService._get_or_404(
            db, user_id=current_user.id, promise_id=promise_id
        )
    db.commit()
    return _to_response(promise)
