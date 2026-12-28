"""Database engine, session management, and RLS context helpers."""

import uuid
from collections.abc import Generator
from functools import lru_cache

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from business_agent.config import get_settings


@lru_cache
def get_engine() -> Engine:
    """Create and cache the SQLAlchemy engine from configured DATABASE_URL."""
    settings = get_settings()
    return create_engine(settings.DATABASE_URL, pool_pre_ping=True)


def get_session_factory(engine: Engine | None = None) -> sessionmaker[Session]:
    """Return a sessionmaker bound to the provided or default engine."""
    return sessionmaker(
        bind=engine or get_engine(),
        autoflush=False,
        expire_on_commit=False,
    )


def set_current_user_id(session: Session, user_id: uuid.UUID | None) -> None:
    """Bind app.current_user_id for the current transaction (used by PostgreSQL RLS)."""
    value = str(user_id) if user_id is not None else ""
    session.execute(
        text("SELECT set_config('app.current_user_id', :uid, true)"),
        {"uid": value},
    )


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a database session per request."""
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()
