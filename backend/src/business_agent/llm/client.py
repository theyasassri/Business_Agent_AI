"""High-level LLM client: structured output validation, repair/retry, caching, and logging."""

import logging
from collections.abc import Callable
from typing import TypeVar

from pydantic import BaseModel, ValidationError
from sqlalchemy.orm import Session

from business_agent.config import Settings, get_settings
from business_agent.core.logging import get_trace_id
from business_agent.database import LLMCall
from business_agent.llm.base import (
    LLMProvider,
    LLMRequest,
    LLMResponse,
    ModelTier,
    StructuredOutputError,
)
from business_agent.llm.factory import create_llm_provider, resolve_model
from business_agent.llm.prompts import PromptRegistry

logger = logging.getLogger(__name__)

ModelT = TypeVar("ModelT", bound=BaseModel)


def _strip_json_fences(raw_text: str) -> str:
    stripped = raw_text.strip()
    if stripped.startswith("```"):
        lines = stripped.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        return "\n".join(lines).strip()
    return stripped


class LLMClient:
    """Provider-agnostic LLM client with schema validation, repair/retry, and DB call logging."""

    def __init__(
        self,
        *,
        settings: Settings | None = None,
        provider: LLMProvider | None = None,
        prompt_registry: PromptRegistry | None = None,
        session_factory: Callable[[], Session] | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.provider = provider or create_llm_provider(self.settings)
        self.prompt_registry = prompt_registry or PromptRegistry()
        self._session_factory = session_factory
        self._response_cache: dict[str, LLMResponse] = {}

    def generate_structured(
        self,
        schema: type[ModelT],
        *,
        system_prompt: str,
        user_prompt: str,
        agent: str,
        prompt_version: str,
        model_tier: ModelTier = "main",
        temperature: float = 0.0,
        max_tokens: int | None = None,
        cache_key: str | None = None,
    ) -> ModelT:
        """Generate and validate structured output (validate, repair, retry, fail safe)."""
        model = resolve_model(model_tier, self.settings)
        trace_id = get_trace_id()
        base_request = LLMRequest(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            model_tier=model_tier,
            response_mime_type="application/json",
            temperature=temperature,
            max_tokens=max_tokens,
            prompt_version=prompt_version,
            agent=agent,
            trace_id=trace_id,
            cache_key=cache_key,
        )

        # 1. Primary attempt
        response = self._call_with_cache(base_request, model)
        parsed, error_detail = self._try_validate(schema, response.text)
        self._log_call(base_request, response, valid_output=parsed is not None)
        if parsed is not None:
            return parsed

        # 2. Repair once
        repair_prompt = self.prompt_registry.get("json_repair", "v1")
        repair_request = LLMRequest(
            system_prompt=repair_prompt.content,
            user_prompt=(
                f"Schema: {schema.model_json_schema()}\n\n"
                f"Validation error:\n{error_detail}\n\n"
                f"Invalid JSON output:\n{response.text}"
            ),
            model_tier=model_tier,
            response_mime_type="application/json",
            temperature=0.0,
            max_tokens=max_tokens,
            prompt_version=repair_prompt.version_tag,
            agent=agent,
            trace_id=trace_id,
        )
        repair_response = self.provider.generate(repair_request, model)
        repaired, error_detail = self._try_validate(schema, repair_response.text)
        self._log_call(repair_request, repair_response, valid_output=repaired is not None)
        if repaired is not None:
            return repaired

        # 3. Retry once (bypass cache)
        retry_response = self.provider.generate(base_request, model)
        retried, error_detail = self._try_validate(schema, retry_response.text)
        self._log_call(base_request, retry_response, valid_output=retried is not None)
        if retried is not None:
            return retried

        # 4. Fail safe
        raise StructuredOutputError(
            f"LLM output failed {schema.__name__} validation after repair and retry",
            details={"validation_error": error_detail},
        )

    def _call_with_cache(self, request: LLMRequest, model: str) -> LLMResponse:
        if request.cache_key:
            full_key = f"{model}:{request.prompt_version}:{request.cache_key}"
            cached = self._response_cache.get(full_key)
            if cached is not None:
                return LLMResponse(
                    text=cached.text,
                    model=cached.model,
                    input_tokens=0,
                    output_tokens=0,
                    cost_usd=cached.cost_usd,
                    latency_ms=0,
                    cached=True,
                )
            response = self.provider.generate(request, model)
            self._response_cache[full_key] = response
            return response
        return self.provider.generate(request, model)

    @staticmethod
    def _try_validate(schema: type[ModelT], raw_text: str) -> tuple[ModelT | None, str | None]:
        cleaned = _strip_json_fences(raw_text)
        try:
            return schema.model_validate_json(cleaned), None
        except ValidationError as exc:
            return None, str(exc)

    def _log_call(self, request: LLMRequest, response: LLMResponse, *, valid_output: bool) -> None:
        if self._session_factory is None:
            return
        try:
            with self._session_factory() as session:
                session.add(
                    LLMCall(
                        trace_id=request.trace_id,
                        agent=request.agent,
                        model=response.model,
                        prompt_version=request.prompt_version,
                        input_tokens=response.input_tokens,
                        output_tokens=response.output_tokens,
                        cost_usd=response.cost_usd,
                        latency_ms=response.latency_ms,
                        valid_output=valid_output,
                    )
                )
                session.commit()
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "Failed to persist llm_calls record",
                extra={"error_type": type(exc).__name__},
            )
