"""Evaluation run registry storing JSON results per git SHA."""

import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

DEFAULT_RESULTS_DIR = Path(__file__).resolve().parent / "results"


class EvalRunRecord(BaseModel):
    """Structured evaluation run record persisted as JSON."""

    suite: str
    git_sha: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    prompt_version: str = "unversioned"
    model: str = "unknown"
    sample_count: int = Field(ge=0)
    metrics: dict[str, float]
    metadata: dict[str, Any] = Field(default_factory=dict)


def get_git_sha(*, short: bool = True) -> str:
    """Return the current git commit SHA or 'unknown' if unavailable."""
    args = ["git", "rev-parse", "--short", "HEAD"] if short else ["git", "rev-parse", "HEAD"]
    try:
        result = subprocess.run(args, capture_output=True, text=True, check=True)
        return result.stdout.strip() or "unknown"
    except (subprocess.SubprocessError, OSError):
        return "unknown"


def save_run(record: EvalRunRecord, results_dir: Path | None = None) -> Path:
    """Persist an EvalRunRecord as JSON keyed by suite, timestamp, and git SHA."""
    target_dir = results_dir or DEFAULT_RESULTS_DIR
    target_dir.mkdir(parents=True, exist_ok=True)
    ts = record.created_at.strftime("%Y%m%dT%H%M%SZ")
    filename = f"{record.suite}_{ts}_{record.git_sha}.json"
    out_path = target_dir / filename
    out_path.write_text(record.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return out_path


def load_run(path: Path) -> EvalRunRecord:
    """Load and validate an EvalRunRecord from JSON."""
    return EvalRunRecord.model_validate_json(path.read_text(encoding="utf-8"))


def find_latest_run(results_dir: Path | None = None, *, suite: str) -> Path | None:
    """Return the newest JSON run file for the given suite, if any."""
    target_dir = results_dir or DEFAULT_RESULTS_DIR
    if not target_dir.is_dir():
        return None
    matches = sorted(target_dir.glob(f"{suite}_*.json"))
    return matches[-1] if matches else None
