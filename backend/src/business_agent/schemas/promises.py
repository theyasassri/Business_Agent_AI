"""Pydantic schemas for Promise extraction and commitment tracking."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

PromiseOwner = Literal["me", "them"]
PromiseCategory = Literal[
    "draft",
    "quote",
    "deliverable",
    "revision",
    "meeting_follow_up",
    "invoice_send",
    "other",
]
CommitmentStrength = Literal["hard", "soft", "conditional"]


class RawPromiseCandidate(BaseModel):
    """Schema produced by the LLM before code-side span verification and date resolution."""

    owner: PromiseOwner
    counterparty: str | None = None
    description: str = Field(min_length=1)
    category: PromiseCategory = "other"
    strength: CommitmentStrength
    due_text: str | None = None
    evidence_quote: str = Field(min_length=1)
    confidence: float = Field(ge=0.0, le=1.0)


class PromiseExtractionOutput(BaseModel):
    """Top-level structured LLM output for promise extraction."""

    promises: list[RawPromiseCandidate] = Field(default_factory=list)


class PromiseCandidate(BaseModel):
    """Verified and timezone-resolved promise candidate (Appendix B)."""

    owner: PromiseOwner
    counterparty: str | None
    description: str
    category: PromiseCategory
    strength: CommitmentStrength
    due_text: str | None
    due_at: datetime | None
    evidence_quote: str
    evidence_start: int = Field(ge=0)
    evidence_end: int = Field(gt=0)
    confidence: float = Field(ge=0.0, le=1.0)
