"""Provider-agnostic LLM interfaces, request/response contracts, and exceptions."""

from dataclasses import dataclass
from decimal import Decimal
from typing import Literal, Protocol

from fastapi import status

from business_agent.core.errors import AppError

ModelTier = Literal["main", "fast", "judge"]


@dataclass(frozen=True)
class LLMRequest:
    """Normalized LLM generation request."""

    system_prompt: str
    user_prompt: str
    model_tier: ModelTier = "main"
    response_mime_type: Literal["text/plain", "application/json"] = "application/json"
    temperature: float = 0.0
    max_tokens: int | None = None
    prompt_version: str = "unversioned"
    agent: str = "unknown"
    trace_id: str | None = None
    cache_key: str | None = None


@dataclass(frozen=True)
class LLMResponse:
    """Normalized LLM generation response with usage metadata."""

    text: str
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: Decimal = Decimal("0")
    latency_ms: int = 0
    cached: bool = False


class LLMProvider(Protocol):
    """Protocol implemented by all LLM provider adapters."""

    name: str

    def generate(self, request: LLMRequest, model: str) -> LLMResponse: ...


class LLMProviderError(AppError):
    """Raised when an upstream LLM provider call fails or times out."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "llm_provider_error",
        status_code: int = status.HTTP_502_BAD_GATEWAY,
        details: object = None,
    ) -> None:
        super().__init__(code=code, message=message, status_code=status_code, details=details)


class StructuredOutputError(AppError):
    """Raised when LLM output fails schema validation after repair and retry."""

    def __init__(self, message: str, *, details: object = None) -> None:
        super().__init__(
            code="llm_invalid_structured_output",
            message=message,
            status_code=status.HTTP_502_BAD_GATEWAY,
            details=details,
        )
