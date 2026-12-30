"""Versioned prompt registry loading prompts from disk."""

from dataclasses import dataclass
from pathlib import Path

from fastapi import status

from business_agent.core.errors import AppError

DEFAULT_PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"


@dataclass(frozen=True)
class PromptTemplate:
    """Loaded versioned prompt template."""

    name: str
    version: str
    content: str

    @property
    def version_tag(self) -> str:
        """Canonical prompt identifier stored in llm_calls.prompt_version."""
        return f"{self.name}:{self.version}"


class PromptRegistry:
    """Loads and caches versioned prompt files (<name>/<version>.md)."""

    def __init__(self, prompts_dir: Path | None = None) -> None:
        self.prompts_dir = prompts_dir or DEFAULT_PROMPTS_DIR
        self._cache: dict[tuple[str, str], PromptTemplate] = {}

    def get(self, name: str, version: str = "v1") -> PromptTemplate:
        """Return a prompt template by name and version."""
        key = (name, version)
        if key in self._cache:
            return self._cache[key]

        path = self.prompts_dir / name / f"{version}.md"
        if not path.is_file():
            raise AppError(
                code="prompt_not_found",
                message=f"Prompt '{name}' version '{version}' not found",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        template = PromptTemplate(
            name=name,
            version=version,
            content=path.read_text(encoding="utf-8").strip(),
        )
        self._cache[key] = template
        return template
