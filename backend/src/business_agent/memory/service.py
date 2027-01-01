"""Memory indexing, hybrid retrieval (vector + keyword + recency), and MemoryContext builder."""

import math
import re
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from business_agent.database import (
    Company,
    CompanyRepository,
    Contact,
    ContactRepository,
    Invoice,
    InvoiceRepository,
    MeetingRepository,
    MemoryChunk,
    MemoryChunkRepository,
    Promise,
    PromiseRepository,
    set_current_user_id,
)
from business_agent.memory.chunker import chunk_text
from business_agent.memory.embeddings import EmbeddingProvider

_WORD_RE = re.compile(r"\w+", re.UNICODE)
_STOPWORDS = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "did",
        "do",
        "for",
        "from",
        "have",
        "i",
        "in",
        "is",
        "me",
        "my",
        "of",
        "on",
        "the",
        "they",
        "to",
        "what",
        "when",
        "who",
        "with",
    }
)


def _extract_terms(text: str) -> set[str]:
    return {
        tok for tok in _WORD_RE.findall(text.lower()) if len(tok) >= 2 and tok not in _STOPWORDS
    }


def _keyword_score(query_terms: set[str], candidate_text: str) -> float:
    if not query_terms:
        return 0.0
    candidate_terms = _extract_terms(candidate_text)
    if not candidate_terms:
        return 0.0
    overlap = len(query_terms & candidate_terms)
    return overlap / len(query_terms)


def _recency_score(created_at: datetime | None, now: datetime) -> float:
    if created_at is None:
        return 0.5
    ts = created_at if created_at.tzinfo is not None else created_at.replace(tzinfo=UTC)
    age_days = max(0.0, (now - ts).total_seconds() / 86400.0)
    return math.exp(-age_days / 30.0)


@dataclass(frozen=True)
class RetrievedChunk:
    """Ranked memory chunk returned by hybrid retrieval."""

    chunk_id: uuid.UUID
    source_type: str | None
    source_id: uuid.UUID | None
    text: str
    score: float
    vector_score: float
    keyword_score: float
    recency_score: float


@dataclass(frozen=True)
class MemoryContext:
    """Structured Business Memory context passed to agents."""

    query: str
    chunks: list[RetrievedChunk]
    promises: list[dict[str, Any]]
    invoices: list[dict[str, Any]]
    companies: list[dict[str, Any]]
    contacts: list[dict[str, Any]]
    meetings: list[dict[str, Any]]


class MemoryService:
    """Service for chunking, embedding, hybrid retrieval, and MemoryContext assembly."""

    def __init__(self, embedder: EmbeddingProvider) -> None:
        self.embedder = embedder

    def index_text(
        self,
        session: Session,
        *,
        user_id: uuid.UUID,
        text: str,
        source_type: str,
        source_id: uuid.UUID | None = None,
        max_tokens: int = 220,
        overlap_tokens: int = 30,
    ) -> list[MemoryChunk]:
        """Chunk text, generate passage embeddings, and persist MemoryChunk rows."""
        chunks = chunk_text(text, max_tokens=max_tokens, overlap_tokens=overlap_tokens)
        if not chunks:
            return []

        vectors = self.embedder.embed([c.text for c in chunks], role="passage")
        repo = MemoryChunkRepository(session, user_id)
        created: list[MemoryChunk] = []
        for chunk, vector in zip(chunks, vectors, strict=True):
            row = MemoryChunk(
                user_id=user_id,
                source_type=source_type,
                source_id=source_id,
                text=chunk.text,
                embedding=vector,
            )
            repo.add(row)
            created.append(row)
        return created

    def search(
        self,
        session: Session,
        *,
        user_id: uuid.UUID,
        query: str,
        limit: int = 8,
        candidate_pool: int = 40,
    ) -> list[RetrievedChunk]:
        """Run hybrid retrieval (pgvector cosine + keyword overlap + recency)."""
        set_current_user_id(session, user_id)
        query_vectors = self.embedder.embed([query], role="query")
        if not query_vectors:
            return []
        query_vec = query_vectors[0]

        distance_expr = MemoryChunk.embedding.cosine_distance(query_vec).label("distance")
        stmt = (
            select(MemoryChunk, distance_expr)
            .where(MemoryChunk.user_id == user_id, MemoryChunk.embedding.is_not(None))
            .order_by(distance_expr)
            .limit(candidate_pool)
        )
        rows = session.execute(stmt).all()
        if not rows:
            return []

        query_terms = _extract_terms(query)
        now = datetime.now(UTC)
        scored: list[RetrievedChunk] = []
        for chunk, distance in rows:
            vec_sim = max(0.0, 1.0 - float(distance))
            kw_sim = _keyword_score(query_terms, chunk.text)
            rec_sim = _recency_score(chunk.created_at, now)
            combined = (0.55 * vec_sim) + (0.35 * kw_sim) + (0.10 * rec_sim)
            scored.append(
                RetrievedChunk(
                    chunk_id=chunk.id,
                    source_type=chunk.source_type,
                    source_id=chunk.source_id,
                    text=chunk.text,
                    score=round(combined, 6),
                    vector_score=round(vec_sim, 6),
                    keyword_score=round(kw_sim, 6),
                    recency_score=round(rec_sim, 6),
                )
            )

        scored.sort(key=lambda item: item.score, reverse=True)
        return scored[:limit]

    def build_context(
        self,
        session: Session,
        *,
        user_id: uuid.UUID,
        query: str,
        chunk_limit: int = 8,
    ) -> MemoryContext:
        """Assemble hybrid memory chunks plus matching structured CRM/promise/invoice records."""
        chunks = self.search(session, user_id=user_id, query=query, limit=chunk_limit)
        query_terms = _extract_terms(query)

        companies = CompanyRepository(session, user_id).list_all()
        contacts = ContactRepository(session, user_id).list_all()
        promises = PromiseRepository(session, user_id).list_all()
        invoices = InvoiceRepository(session, user_id).list_all()
        meetings = MeetingRepository(session, user_id).list_all()

        matched_companies = _filter_companies(companies, query_terms)
        matched_company_ids = {c.id for c in matched_companies}
        matched_contacts = _filter_contacts(contacts, query_terms, matched_company_ids)
        matched_contact_ids = {c.id for c in matched_contacts}

        matched_promises = _filter_promises(
            promises,
            query_terms,
            matched_contact_ids,
        )
        matched_invoices = _filter_invoices(
            invoices,
            query_terms,
            matched_company_ids,
        )

        return MemoryContext(
            query=query,
            chunks=chunks,
            promises=[
                {
                    "id": str(p.id),
                    "owner": p.owner,
                    "description": p.description,
                    "status": p.status,
                    "due_at": p.due_at.isoformat() if p.due_at else None,
                    "evidence_quote": p.evidence_quote,
                }
                for p in matched_promises
            ],
            invoices=[
                {
                    "id": str(inv.id),
                    "number": inv.number,
                    "amount": str(inv.amount) if inv.amount is not None else None,
                    "currency": inv.currency,
                    "status": inv.status,
                    "due_at": inv.due_at.isoformat() if inv.due_at else None,
                }
                for inv in matched_invoices
            ],
            companies=[
                {"id": str(c.id), "name": c.name, "domain": c.domain} for c in matched_companies
            ],
            contacts=[
                {"id": str(c.id), "name": c.name, "email": c.email, "company_id": str(c.company_id)}
                for c in matched_contacts
            ],
            meetings=[
                {
                    "id": str(m.id),
                    "start_at": m.start_at.isoformat() if m.start_at else None,
                }
                for m in meetings[:5]
            ],
        )


def _filter_companies(companies: Any, query_terms: set[str]) -> list[Company]:
    if not query_terms:
        return list(companies)
    return [
        c for c in companies if _keyword_score(query_terms, f"{c.name or ''} {c.domain or ''}") > 0
    ]


def _filter_contacts(
    contacts: Any,
    query_terms: set[str],
    matched_company_ids: set[uuid.UUID],
) -> list[Contact]:
    if not query_terms:
        return list(contacts)
    return [
        c
        for c in contacts
        if c.company_id in matched_company_ids
        or _keyword_score(query_terms, f"{c.name or ''} {c.email or ''}") > 0
    ]


def _filter_promises(
    promises: Any,
    query_terms: set[str],
    matched_contact_ids: set[uuid.UUID],
) -> list[Promise]:
    if not query_terms:
        return list(promises)
    return [
        p
        for p in promises
        if p.contact_id in matched_contact_ids
        or _keyword_score(query_terms, f"{p.description} {p.evidence_quote or ''}") > 0
    ]


def _filter_invoices(
    invoices: Any,
    query_terms: set[str],
    matched_company_ids: set[uuid.UUID],
) -> list[Invoice]:
    if not query_terms:
        return list(invoices)
    return [
        inv
        for inv in invoices
        if inv.company_id in matched_company_ids
        or _keyword_score(query_terms, f"{inv.number or ''} {inv.status or ''}") > 0
    ]
