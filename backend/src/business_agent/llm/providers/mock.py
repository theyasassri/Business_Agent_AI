"""Offline deterministic mock LLM provider for unit, integration, and CI tests."""

from collections.abc import Callable
from decimal import Decimal

from business_agent.llm.base import LLMRequest, LLMResponse

MockResponder = Callable[[LLMRequest, str], str]


class MockLLMProvider:
    """Deterministic offline LLM provider."""

    name = "mock"

    def __init__(
        self,
        *,
        responses: list[str] | None = None,
        responder: MockResponder | None = None,
    ) -> None:
        self._queue: list[str] = list(responses) if responses else []
        self._responder = responder
        self.calls: list[tuple[LLMRequest, str]] = []

    def generate(self, request: LLMRequest, model: str) -> LLMResponse:
        """Return scripted, responder-generated, or default JSON text offline."""
        self.calls.append((request, model))
        if self._queue:
            text = self._queue.pop(0)
        elif self._responder is not None:
            text = self._responder(request, model)
        else:
            text = "{}"

        return LLMResponse(
            text=text,
            model=model,
            input_tokens=max(1, len(request.user_prompt) // 4),
            output_tokens=max(1, len(text) // 4),
            cost_usd=Decimal("0"),
            latency_ms=1,
            cached=False,
        )
