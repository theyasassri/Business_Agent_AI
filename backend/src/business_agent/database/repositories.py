"""User-scoped repositories enforcing RLS context and explicit user_id isolation."""

import uuid
from collections.abc import Sequence
from typing import Any, Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session

from business_agent.database.models import (
    Approval,
    AuditLog,
    Company,
    Contact,
    Deal,
    Invoice,
    Meeting,
    MemoryChunk,
    Promise,
    PromiseEvent,
    RefreshToken,
    User,
)
from business_agent.database.session import set_current_user_id


class HasUserId(Protocol):
    """Protocol for ORM models scoped to a user_id."""

    id: Any
    user_id: Any


class UserRepository:
    """Repository for User records scoped by RLS app.current_user_id."""

    def __init__(self, session: Session, current_user_id: uuid.UUID) -> None:
        self.session = session
        self.current_user_id = current_user_id

    def _apply_rls(self) -> None:
        set_current_user_id(self.session, self.current_user_id)

    def get_by_id(self, user_id: uuid.UUID) -> User | None:
        """Fetch a user by ID under the current user's RLS context."""
        self._apply_rls()
        stmt = select(User).where(User.id == user_id)
        return self.session.execute(stmt).scalar_one_or_none()

    def list_visible(self) -> Sequence[User]:
        """List all user rows visible under the current user's RLS context."""
        self._apply_rls()
        return self.session.execute(select(User)).scalars().all()


class ScopedRepository[ModelT: HasUserId]:
    """Base repository enforcing both RLS session context and query filtering."""

    model: type[ModelT]

    def __init__(self, session: Session, current_user_id: uuid.UUID) -> None:
        self.session = session
        self.current_user_id = current_user_id

    def _apply_rls(self) -> None:
        set_current_user_id(self.session, self.current_user_id)

    def add(self, entity: ModelT) -> ModelT:
        """Persist an entity owned by current_user_id."""
        self._apply_rls()
        self.session.add(entity)
        self.session.flush()
        return entity

    def get_by_id(self, record_id: uuid.UUID | int) -> ModelT | None:
        """Fetch a single record visible to current_user_id."""
        self._apply_rls()
        stmt = select(self.model).where(
            self.model.id == record_id,
            self.model.user_id == self.current_user_id,
        )
        return self.session.execute(stmt).scalar_one_or_none()

    def list_all(self) -> Sequence[ModelT]:
        """List all records visible to current_user_id."""
        self._apply_rls()
        stmt = select(self.model).where(self.model.user_id == self.current_user_id)
        return self.session.execute(stmt).scalars().all()

    def list_visible_unfiltered(self) -> Sequence[ModelT]:
        """List rows relying purely on PostgreSQL RLS (used to verify DB-level isolation)."""
        self._apply_rls()
        return self.session.execute(select(self.model)).scalars().all()


class CompanyRepository(ScopedRepository[Company]):
    model = Company


class ContactRepository(ScopedRepository[Contact]):
    model = Contact


class DealRepository(ScopedRepository[Deal]):
    model = Deal


class MeetingRepository(ScopedRepository[Meeting]):
    model = Meeting


class PromiseRepository(ScopedRepository[Promise]):
    model = Promise


class PromiseEventRepository(ScopedRepository[PromiseEvent]):
    model = PromiseEvent


class InvoiceRepository(ScopedRepository[Invoice]):
    model = Invoice


class MemoryChunkRepository(ScopedRepository[MemoryChunk]):
    model = MemoryChunk


class ApprovalRepository(ScopedRepository[Approval]):
    model = Approval


class AuditLogRepository(ScopedRepository[AuditLog]):
    model = AuditLog


class RefreshTokenRepository(ScopedRepository[RefreshToken]):
    model = RefreshToken
