"""Tests for P0.8 evaluation harness: datasets, metrics, run registry, and regression gate."""

import json
from pathlib import Path

import pytest
from eval.datasets import load_jsonl_dataset
from eval.metrics import (
    brier_score,
    exact_match_accuracy,
    expected_calibration_error,
    interval_coverage,
    precision_recall_f1,
)
from eval.registry import EvalRunRecord, find_latest_run, get_git_sha, load_run, save_run
from eval.regression import check_regression
from eval.regression import main as regression_main


def test_jsonl_dataset_loader_and_split_filter(tmp_path: Path) -> None:
    """Dataset loader parses valid JSONL rows and filters by split."""
    dataset_path = tmp_path / "sample.jsonl"
    rows = [
        {"id": "1", "split": "train", "input_text": "I will send it", "expected": {"owner": "me"}},
        {"id": "2", "split": "test", "input_text": "They will pay", "expected": {"owner": "them"}},
    ]
    dataset_path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")

    all_samples = load_jsonl_dataset(dataset_path)
    assert len(all_samples) == 2

    test_samples = load_jsonl_dataset(dataset_path, split="test")
    assert len(test_samples) == 1
    assert test_samples[0].id == "2"

    bad_path = tmp_path / "bad.jsonl"
    bad_path.write_text('{"missing_id": true}\n', encoding="utf-8")
    with pytest.raises(ValueError):
        load_jsonl_dataset(bad_path)


def test_metric_functions() -> None:
    """Deterministic metric functions compute exact expected values."""
    prf = precision_recall_f1(tp=8, fp=2, fn=2)
    assert prf == {"precision": 0.8, "recall": 0.8, "f1": 0.8}
    assert precision_recall_f1(tp=0, fp=0, fn=0) == {"precision": 0.0, "recall": 0.0, "f1": 0.0}

    assert exact_match_accuracy(["a", "b", "c"], ["a", "x", "c"]) == pytest.approx(0.666667)
    assert brier_score([1, 0], [0.9, 0.1]) == pytest.approx(0.01)
    assert expected_calibration_error([1, 0], [1.0, 0.0], n_bins=5) == 0.0
    assert interval_coverage(
        [10.0, 20.0, 30.0], [5.0, 21.0, 25.0], [15.0, 25.0, 35.0]
    ) == pytest.approx(0.666667)


def test_run_registry_and_regression_gate(tmp_path: Path) -> None:
    """Run registry saves/loads JSON by git SHA and regression gate catches drops."""
    sha = get_git_sha()
    assert sha

    baseline = EvalRunRecord(
        suite="promises",
        git_sha=sha,
        prompt_version="extract:v1",
        model="mock-main",
        sample_count=50,
        metrics={"f1": 0.86, "ece": 0.05},
    )
    baseline_path = save_run(baseline, results_dir=tmp_path)
    assert baseline_path.is_file()
    assert sha in baseline_path.name
    assert load_run(baseline_path).metrics["f1"] == 0.86
    assert find_latest_run(tmp_path, suite="promises") == baseline_path

    # Within tolerance -> pass
    passing = EvalRunRecord(
        suite="promises",
        git_sha=sha,
        prompt_version="extract:v2",
        model="mock-main",
        sample_count=50,
        metrics={"f1": 0.85, "ece": 0.06},
    )
    passing_path = save_run(passing, results_dir=tmp_path)
    assert (
        regression_main(
            [
                "--baseline",
                str(baseline_path),
                "--current",
                str(passing_path),
                "--tolerance",
                "0.02",
            ]
        )
        == 0
    )

    # Regression beyond tolerance (f1 dropped by 0.10, ece increased by 0.08) -> fail
    failing_report = check_regression(
        baseline.metrics,
        {"f1": 0.76, "ece": 0.13},
        default_tolerance=0.02,
    )
    assert failing_report.passed is False
    assert all(not c.passed for c in failing_report.checks)
