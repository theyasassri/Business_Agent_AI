"""JSONL dataset loaders and validation schemas for evaluation suites."""

from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field

SplitName = Literal["train", "dev", "test"]


class EvalSample(BaseModel):
    """Single gold-labelled evaluation record."""

    id: str
    split: SplitName = "test"
    input_text: str
    expected: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)


def load_jsonl_dataset(path: Path, *, split: SplitName | None = None) -> list[EvalSample]:
    """Load and validate samples from a JSONL file, optionally filtered by split."""
    if not path.is_file():
        raise FileNotFoundError(f"Evaluation dataset not found: {path}")

    samples: list[EvalSample] = []
    for line_no, raw_line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        stripped = raw_line.strip()
        if not stripped:
            continue
        try:
            sample = EvalSample.model_validate_json(stripped)
        except Exception as exc:
            raise ValueError(f"Invalid dataset row at {path}:{line_no}: {exc}") from exc

        if split is None or sample.split == split:
            samples.append(sample)

    return samples
