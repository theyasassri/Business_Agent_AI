"""Tests for P1.3 Promise gold dataset schema, verbatim quotes, and two-annotator agreement."""

from pathlib import Path

from eval.agreement import cohens_kappa, compute_promise_iaa
from eval.datasets import load_jsonl_dataset

from business_agent.agents.promise_tracker import verify_evidence_span
from business_agent.schemas import RawPromiseCandidate

_REPO_ROOT = Path(__file__).resolve().parents[2]
_PROMISES_DIR = _REPO_ROOT / "eval" / "data" / "promises"


def test_gold_promise_dataset_is_valid_and_verbatim() -> None:
    """Every gold sample parses cleanly, covers all splits, and has verbatim quotes."""
    gold_path = _PROMISES_DIR / "gold_v1.jsonl"
    samples = load_jsonl_dataset(gold_path)
    assert len(samples) >= 20

    splits = {s.split for s in samples}
    assert splits == {"train", "dev", "test"}

    source_types = {s.metadata.get("source_type") for s in samples}
    assert {"email", "meeting_note", "voice_transcript", "chat"}.issubset(source_types)

    for sample in samples:
        promises = sample.expected.get("promises")
        assert isinstance(promises, list)
        for item in promises:
            # Ensure annotation conforms to RawPromiseCandidate fields (with default confidence)
            candidate = RawPromiseCandidate.model_validate({**item, "confidence": 1.0})
            span = verify_evidence_span(sample.input_text, candidate.evidence_quote)
            assert span is not None, (
                f"Sample {sample.id} quote not verbatim in input_text: {candidate.evidence_quote}"
            )


def test_two_annotator_agreement_on_10_item_subset() -> None:
    """Compute inter-annotator agreement across the 10-item Annotator B subset."""
    gold = load_jsonl_dataset(_PROMISES_DIR / "gold_v1.jsonl")
    annotator_b = load_jsonl_dataset(_PROMISES_DIR / "annotator_b_subset.jsonl")
    assert len(annotator_b) == 10

    report = compute_promise_iaa(gold, annotator_b)
    assert report.shared_samples == 10
    assert report.matched_promises >= 8
    assert report.span_f1 == 1.0
    assert report.owner_agreement == 1.0
    assert report.owner_cohens_kappa == 1.0
    assert report.strength_agreement == 1.0
    assert report.due_text_agreement == 1.0

    assert cohens_kappa(["me", "them"], ["me", "them"]) == 1.0
    assert cohens_kappa(["me", "them"], ["them", "me"]) < 0.0
