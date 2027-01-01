"""Tests for P1.1 Memory layer: chunker offsets, E5 prefixes, hybrid retrieval, MemoryContext."""

import os
import uuid
from decimal import Decimal

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from business_agent.config import Settings, get_settings
from business_agent.database import Company, Contact, Invoice, Promise, User
from business_agent.memory import (
    DeterministicHashEmbeddingProvider,
    MemoryService,
    SentenceTransformerEmbeddingProvider,
    chunk_text,
    create_embedding_provider,
    format_e5_input,
)


def test_chunker_preserves_exact_source_offsets() -> None:
    """Every emitted chunk matches source[start_offset:end_offset] exactly."""
    source = (
        "Meeting notes with Acme Corp. We discussed the Q1 redesign.\n\n"
        "I promised to send the revised proposal by Friday afternoon. "
        "They will review the budget and confirm next week.\n\n"
        "Also followed up on invoice INV-101."
    )
    chunks = chunk_text(source, max_tokens=15, overlap_tokens=4)
    assert len(chunks) >= 2
    for chunk in chunks:
        assert source[chunk.start_offset : chunk.end_offset] == chunk.text
        assert chunk.token_estimate >= 1

    assert chunk_text("   ") == []


def test_e5_prefixes_and_embedding_factory() -> None:
    """E5 models apply query/passage prefixes and deterministic embedder handles en/si/ta."""
    assert (
        format_e5_input("Acme quote", "query", "intfloat/multilingual-e5-base")
        == "query: Acme quote"
    )
    assert (
        format_e5_input("Acme quote", "passage", "intfloat/multilingual-e5-base")
        == "passage: Acme quote"
    )

    mock_settings = Settings(ENV="test", EMBEDDING_PROVIDER="mock", EMBEDDING_DIMENSION=768)
    embedder = create_embedding_provider(mock_settings)
    assert isinstance(embedder, DeterministicHashEmbeddingProvider)

    vecs = embedder.embed(
        ["Send Acme the proposal", "ඔව් හෙට යවන්නම්", "நாளை அனுப்புகிறேன்"],
        role="passage",
    )
    assert len(vecs) == 3
    assert all(len(v) == 768 for v in vecs)

    local_settings = Settings(ENV="test", EMBEDDING_PROVIDER="local", EMBEDDING_DIMENSION=768)
    assert isinstance(
        create_embedding_provider(local_settings), SentenceTransformerEmbeddingProvider
    )


def test_acme_promise_retrieval_and_rls_isolation() -> None:
    """'what did I promise Acme?' returns Acme promise, chunk, and invoice under RLS."""
    db_url = os.environ.get("TEST_DATABASE_URL") or get_settings().DATABASE_URL
    engine = create_engine(db_url, pool_pre_ping=True)
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except OperationalError as exc:
        pytest.skip(f"PostgreSQL test database not reachable: {exc}")

    embedder = DeterministicHashEmbeddingProvider(dimension=get_settings().EMBEDDING_DIMENSION)
    service = MemoryService(embedder=embedder)

    user_a_id = uuid.uuid4()
    user_b_id = uuid.uuid4()

    with engine.connect() as conn:
        transaction = conn.begin()
        try:
            with Session(bind=conn) as session:
                session.add_all(
                    [
                        User(id=user_a_id, email=f"mem-a-{user_a_id.hex[:8]}@example.com"),
                        User(id=user_b_id, email=f"mem-b-{user_b_id.hex[:8]}@example.com"),
                    ]
                )
                session.flush()

                # User A: Acme + Beta Corp records
                acme = Company(user_id=user_a_id, name="Acme Holdings", domain="acme.lk")
                beta = Company(user_id=user_a_id, name="Beta Traders", domain="beta.lk")
                session.add_all([acme, beta])
                session.flush()

                acme_contact = Contact(
                    user_id=user_a_id, company_id=acme.id, name="Nimal", email="nimal@acme.lk"
                )
                beta_contact = Contact(
                    user_id=user_a_id, company_id=beta.id, name="Kamal", email="kamal@beta.lk"
                )
                session.add_all([acme_contact, beta_contact])
                session.flush()

                acme_promise = Promise(
                    user_id=user_a_id,
                    contact_id=acme_contact.id,
                    owner="me",
                    description="Send the revised LKR quote to Acme",
                    status="confirmed",
                    evidence_quote="I will send the revised LKR quote to Acme by Friday.",
                )
                beta_promise = Promise(
                    user_id=user_a_id,
                    contact_id=beta_contact.id,
                    owner="me",
                    description="Ship Beta packaging samples",
                    status="confirmed",
                )
                session.add_all([acme_promise, beta_promise])

                acme_invoice = Invoice(
                    user_id=user_a_id,
                    company_id=acme.id,
                    number="INV-ACME-01",
                    amount=Decimal("150000"),
                    currency="LKR",
                    status="unpaid",
                )
                session.add(acme_invoice)
                session.flush()

                # Index notes for both User A and User B
                service.index_text(
                    session,
                    user_id=user_a_id,
                    text=(
                        "Call with Acme: I promised to send the revised LKR quote "
                        "to Acme by Friday."
                    ),
                    source_type="meeting_note",
                )
                service.index_text(
                    session,
                    user_id=user_a_id,
                    text="Internal reminder: renew office internet subscription next month.",
                    source_type="note",
                )
                service.index_text(
                    session,
                    user_id=user_b_id,
                    text="User B private note about Acme that User A must never see.",
                    source_type="note",
                )

                # Enforce RLS via non-superuser role
                session.execute(text("SET LOCAL ROLE cos_app"))

                ctx = service.build_context(
                    session,
                    user_id=user_a_id,
                    query="what did I promise Acme?",
                )

                assert ctx.chunks
                assert "Acme" in ctx.chunks[0].text
                assert all("User B private" not in c.text for c in ctx.chunks)

                promise_ids = {p["id"] for p in ctx.promises}
                assert str(acme_promise.id) in promise_ids
                assert str(beta_promise.id) not in promise_ids

                invoice_numbers = {inv["number"] for inv in ctx.invoices}
                assert "INV-ACME-01" in invoice_numbers
        finally:
            transaction.rollback()
