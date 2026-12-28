"""Integration tests proving PostgreSQL Row-Level Security (RLS) isolates user data."""

import os
import uuid
from decimal import Decimal

import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from business_agent.config import get_settings
from business_agent.database import (
    Approval,
    ApprovalRepository,
    AuditLog,
    AuditLogRepository,
    Company,
    CompanyRepository,
    Contact,
    ContactRepository,
    Deal,
    DealRepository,
    DependencyEvent,
    Invoice,
    InvoiceRepository,
    Meeting,
    MeetingRepository,
    MemoryChunk,
    MemoryChunkRepository,
    Payment,
    Promise,
    PromiseRepository,
    User,
    UserRepository,
    set_current_user_id,
)


def _get_test_db_url() -> str:
    return os.environ.get("TEST_DATABASE_URL") or get_settings().DATABASE_URL


def test_rls_user_isolation_across_all_repositories() -> None:
    """User A cannot read User B's rows through any repository under non-superuser RLS."""
    settings = get_settings()
    engine = create_engine(_get_test_db_url(), pool_pre_ping=True)

    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except OperationalError as exc:
        pytest.skip(f"PostgreSQL test database not reachable: {exc}")

    user_a_id = uuid.uuid4()
    user_b_id = uuid.uuid4()

    with engine.connect() as conn:
        transaction = conn.begin()
        try:
            with Session(bind=conn) as session:
                user_a = User(id=user_a_id, email=f"a-{user_a_id.hex[:8]}@example.com")
                user_b = User(id=user_b_id, email=f"b-{user_b_id.hex[:8]}@example.com")
                session.add_all([user_a, user_b])
                session.flush()

                comp_a = Company(user_id=user_a_id, name="Acme A")
                comp_b = Company(user_id=user_b_id, name="Acme B")
                session.add_all([comp_a, comp_b])
                session.flush()

                contact_a = Contact(user_id=user_a_id, company_id=comp_a.id, name="Alice")
                contact_b = Contact(user_id=user_b_id, company_id=comp_b.id, name="Bob")
                session.add_all([contact_a, contact_b])
                session.flush()

                deal_a = Deal(
                    user_id=user_a_id,
                    company_id=comp_a.id,
                    stage="open",
                    value=Decimal("1000"),
                )
                deal_b = Deal(
                    user_id=user_b_id,
                    company_id=comp_b.id,
                    stage="open",
                    value=Decimal("2000"),
                )
                session.add_all([deal_a, deal_b])
                session.flush()

                meet_a = Meeting(user_id=user_a_id, deal_id=deal_a.id)
                meet_b = Meeting(user_id=user_b_id, deal_id=deal_b.id)
                session.add_all([meet_a, meet_b])
                session.flush()

                prom_a = Promise(user_id=user_a_id, owner="me", description="A promise")
                prom_b = Promise(user_id=user_b_id, owner="me", description="B promise")
                session.add_all([prom_a, prom_b])
                session.flush()

                dep_a = DependencyEvent(promise_id=prom_a.id, blocked_on="CLIENT", reason="A wait")
                dep_b = DependencyEvent(promise_id=prom_b.id, blocked_on="CLIENT", reason="B wait")
                session.add_all([dep_a, dep_b])
                session.flush()

                inv_a = Invoice(user_id=user_a_id, number="INV-A", amount=Decimal("500"))
                inv_b = Invoice(user_id=user_b_id, number="INV-B", amount=Decimal("900"))
                session.add_all([inv_a, inv_b])
                session.flush()

                pay_a = Payment(invoice_id=inv_a.id, amount=Decimal("500"))
                pay_b = Payment(invoice_id=inv_b.id, amount=Decimal("900"))
                session.add_all([pay_a, pay_b])
                session.flush()

                vec = [0.01] * settings.EMBEDDING_DIMENSION
                mem_a = MemoryChunk(user_id=user_a_id, text="Secret note A", embedding=vec)
                mem_b = MemoryChunk(user_id=user_b_id, text="Secret note B", embedding=vec)
                session.add_all([mem_a, mem_b])
                session.flush()

                appr_a = Approval(user_id=user_a_id, agent="promise_tracker", status="pending")
                appr_b = Approval(user_id=user_b_id, agent="promise_tracker", status="pending")
                session.add_all([appr_a, appr_b])
                session.flush()

                audit_a = AuditLog(user_id=user_a_id, actor="system", action="create_a")
                audit_b = AuditLog(user_id=user_b_id, actor="system", action="create_b")
                session.add_all([audit_a, audit_b])
                session.flush()

                # Switch to non-superuser role so PostgreSQL genuinely enforces RLS
                session.execute(text("SET LOCAL ROLE cos_app"))

                # 1. Fail closed when no current user is bound
                set_current_user_id(session, None)
                assert session.execute(select(User)).scalars().all() == []
                assert session.execute(select(Promise)).scalars().all() == []

                # 2. UserRepository isolation
                user_repo_a = UserRepository(session, user_a_id)
                assert [u.id for u in user_repo_a.list_visible()] == [user_a_id]
                assert user_repo_a.get_by_id(user_b_id) is None

                # 3. Every ScopedRepository isolates User A from User B (both filtered & pure RLS)
                cases = [
                    (CompanyRepository(session, user_a_id), comp_a.id, comp_b.id),
                    (ContactRepository(session, user_a_id), contact_a.id, contact_b.id),
                    (DealRepository(session, user_a_id), deal_a.id, deal_b.id),
                    (MeetingRepository(session, user_a_id), meet_a.id, meet_b.id),
                    (PromiseRepository(session, user_a_id), prom_a.id, prom_b.id),
                    (InvoiceRepository(session, user_a_id), inv_a.id, inv_b.id),
                    (MemoryChunkRepository(session, user_a_id), mem_a.id, mem_b.id),
                    (ApprovalRepository(session, user_a_id), appr_a.id, appr_b.id),
                    (AuditLogRepository(session, user_a_id), audit_a.id, audit_b.id),
                ]
                for repo, id_a, id_b in cases:
                    visible_rls = repo.list_visible_unfiltered()
                    assert [row.id for row in visible_rls] == [id_a]
                    visible_filtered = repo.list_all()
                    assert [row.id for row in visible_filtered] == [id_a]
                    assert repo.get_by_id(id_a) is not None
                    assert repo.get_by_id(id_b) is None

                # 4. Indirect FK-scoped RLS tables (dependency_events & payments)
                set_current_user_id(session, user_a_id)
                deps = session.execute(select(DependencyEvent)).scalars().all()
                assert [d.id for d in deps] == [dep_a.id]
                pays = session.execute(select(Payment)).scalars().all()
                assert [p.id for p in pays] == [pay_a.id]
        finally:
            transaction.rollback()
