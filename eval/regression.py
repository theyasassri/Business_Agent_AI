"""Regression-gate checker and CLI comparing evaluation runs against a baseline."""

import argparse
import json
import sys
from pathlib import Path

from pydantic import BaseModel

from eval.registry import load_run


class MetricCheck(BaseModel):
    """Comparison result for a single metric."""

    metric: str
    baseline: float
    current: float
    delta: float
    tolerance: float
    direction: str
    passed: bool


class RegressionReport(BaseModel):
    """Overall regression-gate outcome."""

    passed: bool
    checks: list[MetricCheck]
    missing_metrics: list[str]


def check_regression(
    baseline_metrics: dict[str, float],
    current_metrics: dict[str, float],
    *,
    default_tolerance: float = 0.02,
    tolerances: dict[str, float] | None = None,
    lower_is_better: set[str] | None = None,
) -> RegressionReport:
    """Compare current metrics against baseline within allowed tolerances."""
    if default_tolerance < 0:
        raise ValueError("default_tolerance must be non-negative")

    tol_map = tolerances or {}
    lower_set = lower_is_better or {"brier", "ece", "mae", "error_rate", "failure_rate"}

    checks: list[MetricCheck] = []
    missing_metrics: list[str] = []

    for metric, base_val in sorted(baseline_metrics.items()):
        if metric not in current_metrics:
            missing_metrics.append(metric)
            continue

        curr_val = current_metrics[metric]
        tol = tol_map.get(metric, default_tolerance)
        delta = round(curr_val - base_val, 6)

        if metric in lower_set:
            passed = curr_val <= base_val + tol
            direction = "lower_is_better"
        else:
            passed = curr_val >= base_val - tol
            direction = "higher_is_better"

        checks.append(
            MetricCheck(
                metric=metric,
                baseline=base_val,
                current=curr_val,
                delta=delta,
                tolerance=tol,
                direction=direction,
                passed=passed,
            )
        )

    overall_passed = not missing_metrics and all(c.passed for c in checks)
    return RegressionReport(
        passed=overall_passed,
        checks=checks,
        missing_metrics=missing_metrics,
    )


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for regression-gate checks."""
    parser = argparse.ArgumentParser(description="Check evaluation run for metric regressions.")
    parser.add_argument("--baseline", type=Path, required=True, help="Baseline run JSON file")
    parser.add_argument("--current", type=Path, required=True, help="Current run JSON file")
    parser.add_argument("--tolerance", type=float, default=0.02, help="Allowed regression delta")
    args = parser.parse_args(argv)

    baseline = load_run(args.baseline)
    current = load_run(args.current)
    report = check_regression(
        baseline.metrics,
        current.metrics,
        default_tolerance=args.tolerance,
    )
    print(json.dumps(report.model_dump(mode="json"), indent=2))
    return 0 if report.passed else 1


if __name__ == "__main__":
    sys.exit(main())
