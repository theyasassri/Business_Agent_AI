"""Google Gemini REST API provider adapter."""

import time
from decimal import Decimal
from typing import Any

import httpx
from fastapi import status

from business_agent.llm.base import LLMProviderError, LLMRequest, LLMResponse


class GeminiLLMProvider:
    """Calls Gemini generateContent REST API with timeouts and structured usage extraction."""

    name = "gemini"

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str = "https://generativelanguage.googleapis.com/v1beta",
        timeout_seconds: float = 30.0,
        http_client: httpx.Client | None = None,
    ) -> None:
        if not api_key:
            raise LLMProviderError(
                "GEMINI_API_KEY is not configured",
                code="llm_not_configured",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._timeout_seconds = timeout_seconds
        self._http_client = http_client

    def generate(self, request: LLMRequest, model: str) -> LLMResponse:
        """Execute a Gemini generateContent call and normalize the response."""
        if not model:
            raise LLMProviderError(
                "LLM model ID is not configured for Gemini",
                code="llm_not_configured",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        url = f"{self._base_url}/models/{model}:generateContent"
        generation_config: dict[str, Any] = {
            "temperature": request.temperature,
            "responseMimeType": request.response_mime_type,
        }
        if request.max_tokens is not None:
            generation_config["maxOutputTokens"] = request.max_tokens

        payload: dict[str, Any] = {
            "systemInstruction": {"parts": [{"text": request.system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": request.user_prompt}]}],
            "generationConfig": generation_config,
        }
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self._api_key,
        }

        start = time.perf_counter()
        try:
            if self._http_client is not None:
                resp = self._http_client.post(
                    url, json=payload, headers=headers, timeout=self._timeout_seconds
                )
            else:
                with httpx.Client(timeout=self._timeout_seconds) as client:
                    resp = client.post(url, json=payload, headers=headers)
        except httpx.TimeoutException as exc:
            raise LLMProviderError(
                "Gemini API request timed out",
                code="llm_timeout",
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            ) from exc
        except httpx.HTTPError as exc:
            raise LLMProviderError(
                f"Gemini API transport error: {type(exc).__name__}",
                code="llm_transport_error",
            ) from exc

        latency_ms = max(1, int((time.perf_counter() - start) * 1000))

        if resp.status_code != 200:
            raise LLMProviderError(
                f"Gemini API returned HTTP {resp.status_code}",
                details={"status_code": resp.status_code},
            )

        data = resp.json()
        candidates = data.get("candidates") or []
        if not candidates:
            raise LLMProviderError("Gemini API returned no candidates")

        parts = candidates[0].get("content", {}).get("parts") or []
        text = "".join(str(part.get("text", "")) for part in parts).strip()
        if not text:
            raise LLMProviderError("Gemini API returned empty candidate text")

        usage = data.get("usageMetadata") or {}
        input_tokens = int(usage.get("promptTokenCount", 0))
        output_tokens = int(usage.get("candidatesTokenCount", 0))

        return LLMResponse(
            text=text,
            model=str(data.get("modelVersion") or model),
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost_usd=Decimal("0"),
            latency_ms=latency_ms,
            cached=False,
        )
