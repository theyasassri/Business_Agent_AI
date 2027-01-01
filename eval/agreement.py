"""Inter-annotator agreement (IAA) calculation for promise extraction datasets."""

from collections.abc import Sequence

from pydantic import BaseModel

from eval.datasets import EvalSample
from eval.metrics import exact_match_accuracy, precision_recall_f1


class PromiseIAAReport(BaseModel):
    """Two-annotator agreement summary."""

    shared_samples: int
    matched_promises: int
    span_f1: float
    owner_agreement: float
    owner_cohens_kappa: float
    strength_agreement: float
    due_text_agreement: float


def cohens_kappa(labels_a: Sequence[str], labels_b: Sequence[str]) -> float:
    """Compute Cohen's kappa for two equal-length categorical label sequences."""
    if len(labels_a) != len(labels_b):
        raise ValueError("Label sequences must have equal length")
    n = len(labels_a)
    if n == 0:
        return 0.0

    observed = sum(1 for a, b in zip(labels_a, labels_b, strict=True) if a == b) / n
    categories = set(labels_a) | set(labels_b)
    expected = sum((labels_a.count(cat) / n) * (labels_b.count(cat) / n) for cat in categories)
    if expected >= 1.0:
        return 1.0 if observed >= 1.0 else 0.0
    return round((observed - expected) / (1.0 - expected), 6)


def _quotes_match(quote_a: str, quote_b: str) -> bool:
    qa = quote_a.strip()
    qb = quote_b.strip()
    return bool(qa and qb and (qa == qb or qa in qb or qb in qa))


def compute_promise_iaa(
    annotator_a: Sequence[EvalSample],
    annotator_b: Sequence[EvalSample],
) -> PromiseIAAReport:
    """Compute two-annotator agreement on overlapping sample IDs."""
    by_id_a = {s.id: s for s in annotator_a}
    by_id_b = {s.id: s for s in annotator_b}
    shared_ids = sorted(set(by_id_a.keys()) & set(by_id_b.keys()))
    if not shared_ids:
        raise ValueError("No overlapping sample IDs between annotators")

    tp = 0
    fp = 0
    fn = 0
    owners_a: list[str] = []
    owners_b: list[str] = []
    strengths_a: list[str] = []
    strengths_b: list[str] = []
    due_a: list[str] = []
    due_b: list[str] = []

    for sample_id in shared_ids:
        list_a = list(by_id_a[sample_id].expected.get("promises", []))
        list_b = list(by_id_b[sample_id].expected.get("promises", []))
        used_b: set[int] = set()

        for item_a in list_a:
            quote_a = str(item_a.get("evidence_quote", ""))
            match_idx: int | None = None
            for idx_b, item_b in enumerate(list_b):
                if idx_b in used_b:
                    continue
                if _quotes_match(quote_a, str(item_b.get("evidence_quote", ""))):
                    match_idx = idx_b
                    break

            if match_idx is not None:
                used_b.add(match_idx)
                tp += 1
                item_b = list_b[match_idx]
                owners_a.append(str(item_a.get("owner", "")))
                owners_b.append(str(item_b.get("owner", "")))
                strengths_a.append(str(item_a.get("strength", "")))
                strengths_b.append(str(item_b.get("strength", "")))
                due_a.append(str(item_a.get("due_text") or ""))
                due_b.append(str(item_b.get("due_text") or ""))
            else:
                fn += 1

        fp += len(list_b) - len(used_b)

    prf = precision_recall_f1(tp=tp, fp=fp, fn=fn)
    return PromiseIAAReport(
        shared_samples=len(shared_ids),
        matched_promises=tp,
        span_f1=prf["f1"],
        owner_agreement=exact_match_accuracy(owners_a, owners_b),
        owner_cohens_kappa=cohens_kappa(owners_a, owners_b),
        strength_agreement=exact_match_accuracy(strengths_a, strengths_b),
        due_text_agreement=exact_match_accuracy(due_a, due_b),
    )
