"""Promise extractor with verbatim evidence-span verification and code-side date resolution."""

from dataclasses import dataclass
from datetime import UTC, datetime

from business_agent.agents.promise_tracker.date_resolver import resolve_due_date
from business_agent.config import get_settings
from business_agent.llm import LLMClient, ModelTier
from business_agent.schemas import PromiseCandidate, PromiseExtractionOutput


@dataclass(frozen=True)
class ExtractionResult:
    """Result of running PromiseExtractor on a source text."""

    candidates: list[PromiseCandidate]
    rejected_count: int


def verify_evidence_span(source_text: str, quote: str) -> tuple[int, int] | None:
    """Verify that quote exists verbatim inside source_text and return [start, end)."""
    if not quote:
        return None
    idx = source_text.find(quote)
    if idx == -1:
        return None
    return idx, idx + len(quote)


class PromiseExtractor:
    """Extracts PromiseCandidate items using LLMClient + deterministic verification."""

    def __init__(self, llm_client: LLMClient) -> None:
        self.llm_client = llm_client

    def extract(
        self,
        source_text: str,
        *,
        reference_time: datetime | None = None,
        user_timezone: str | None = None,
        model_tier: ModelTier = "main",
        prompt_version_name: str = "v1",
    ) -> ExtractionResult:
        """Extract, span-verify, and timezone-resolve promises from untrusted source_text."""
        if not source_text or not source_text.strip():
            return ExtractionResult(candidates=[], rejected_count=0)

        tz = user_timezone or get_settings().DEFAULT_TIMEZONE
        ref_time = reference_time or datetime.now(UTC)

        prompt_tpl = self.llm_client.prompt_registry.get("promise_extract", prompt_version_name)
        wrapped_input = f"<UNTRUSTED_TEXT>\n{source_text}\n</UNTRUSTED_TEXT>"

        raw_output = self.llm_client.generate_structured(
            PromiseExtractionOutput,
            system_prompt=prompt_tpl.content,
            user_prompt=wrapped_input,
            agent="promise_tracker",
            prompt_version=prompt_tpl.version_tag,
            model_tier=model_tier,
        )

        verified: list[PromiseCandidate] = []
        rejected_count = 0

        for item in raw_output.promises:
            span = verify_evidence_span(source_text, item.evidence_quote)
            if span is None:
                rejected_count += 1
                continue

            start_idx, end_idx = span
            resolved_due = resolve_due_date(
                item.due_text,
                reference_time=ref_time,
                user_timezone=tz,
            )

            verified.append(
                PromiseCandidate(
                    owner=item.owner,
                    counterparty=item.counterparty,
                    description=item.description,
                    category=item.category,
                    strength=item.strength,
                    due_text=item.due_text,
                    due_at=resolved_due,
                    evidence_quote=item.evidence_quote,
                    evidence_start=start_idx,
                    evidence_end=end_idx,
                    confidence=item.confidence,
                )
            )

        return ExtractionResult(candidates=verified, rejected_count=rejected_count)
