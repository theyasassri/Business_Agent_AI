"""Deterministic evaluation metric functions."""

from collections.abc import Sequence


def precision_recall_f1(tp: int, fp: int, fn: int) -> dict[str, float]:
    """Compute precision, recall, and F1 from confusion counts."""
    if tp < 0 or fp < 0 or fn < 0:
        raise ValueError("Confusion counts must be non-negative")

    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    return {
        "precision": round(precision, 6),
        "recall": round(recall, 6),
        "f1": round(f1, 6),
    }


def exact_match_accuracy(y_true: Sequence[object], y_pred: Sequence[object]) -> float:
    """Compute fraction of exact matches between ground-truth and predicted sequences."""
    if len(y_true) != len(y_pred):
        raise ValueError("y_true and y_pred must have equal length")
    if not y_true:
        return 0.0
    matches = sum(1 for truth, pred in zip(y_true, y_pred, strict=True) if truth == pred)
    return round(matches / len(y_true), 6)


def brier_score(y_true: Sequence[int | bool], y_prob: Sequence[float]) -> float:
    """Compute mean squared error of binary probabilistic predictions."""
    if len(y_true) != len(y_prob):
        raise ValueError("y_true and y_prob must have equal length")
    if not y_true:
        return 0.0
    total = 0.0
    for truth, prob in zip(y_true, y_prob, strict=True):
        if not 0.0 <= prob <= 1.0:
            raise ValueError(f"Probability out of [0, 1] range: {prob}")
        total += (prob - float(bool(truth))) ** 2
    return round(total / len(y_true), 6)


def expected_calibration_error(
    y_true: Sequence[int | bool],
    y_prob: Sequence[float],
    *,
    n_bins: int = 10,
) -> float:
    """Compute equal-width Expected Calibration Error (ECE) over [0, 1]."""
    if len(y_true) != len(y_prob):
        raise ValueError("y_true and y_prob must have equal length")
    if n_bins < 1:
        raise ValueError("n_bins must be >= 1")
    if not y_true:
        return 0.0

    bin_totals: list[int] = [0] * n_bins
    bin_prob_sums: list[float] = [0.0] * n_bins
    bin_acc_sums: list[float] = [0.0] * n_bins

    for truth, prob in zip(y_true, y_prob, strict=True):
        if not 0.0 <= prob <= 1.0:
            raise ValueError(f"Probability out of [0, 1] range: {prob}")
        idx = min(n_bins - 1, int(prob * n_bins))
        bin_totals[idx] += 1
        bin_prob_sums[idx] += prob
        bin_acc_sums[idx] += float(bool(truth))

    n = len(y_true)
    ece = 0.0
    for count, prob_sum, acc_sum in zip(bin_totals, bin_prob_sums, bin_acc_sums, strict=True):
        if count > 0:
            avg_prob = prob_sum / count
            avg_acc = acc_sum / count
            ece += (count / n) * abs(avg_acc - avg_prob)
    return round(ece, 6)


def interval_coverage(
    y_true: Sequence[float],
    lower: Sequence[float],
    upper: Sequence[float],
) -> float:
    """Compute empirical fraction of values falling within [lower, upper]."""
    if not (len(y_true) == len(lower) == len(upper)):
        raise ValueError("y_true, lower, and upper must have equal length")
    if not y_true:
        return 0.0
    covered = sum(1 for y, lo, hi in zip(y_true, lower, upper, strict=True) if lo <= y <= hi)
    return round(covered / len(y_true), 6)
