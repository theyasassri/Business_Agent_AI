"""Factory functions for model routing and LLM provider instantiation."""

from fastapi import status

from business_agent.config import Settings
from business_agent.llm.base import LLMProvider, LLMProviderError, ModelTier
from business_agent.llm.providers.gemini import GeminiLLMProvider
from business_agent.llm.providers.mock import MockLLMProvider


def resolve_model(tier: ModelTier, settings: Settings) -> str:
    """Resolve the configured model ID for the requested tier."""
    mapping = {
        "main": settings.LLM_MODEL_MAIN,
        "fast": settings.LLM_MODEL_FAST or settings.LLM_MODEL_MAIN,
        "judge": settings.LLM_MODEL_JUDGE or settings.LLM_MODEL_MAIN,
    }
    model = mapping[tier].strip()
    if model:
        return model
    if settings.LLM_PROVIDER == "mock":
        return f"mock-{tier}"
    raise LLMProviderError(
        f"Model for tier '{tier}' is not configured "
        f"(set LLM_MODEL_MAIN / LLM_MODEL_{tier.upper()})",
        code="llm_not_configured",
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
    )


def create_llm_provider(settings: Settings) -> LLMProvider:
    """Instantiate the configured LLM provider adapter."""
    if settings.LLM_PROVIDER == "mock":
        return MockLLMProvider()
    if settings.LLM_PROVIDER == "gemini":
        return GeminiLLMProvider(
            api_key=settings.GEMINI_API_KEY,
            base_url=settings.GEMINI_BASE_URL,
            timeout_seconds=settings.LLM_TIMEOUT_SECONDS,
        )
    raise LLMProviderError(
        f"LLM provider '{settings.LLM_PROVIDER}' is not implemented yet",
        code="llm_provider_not_implemented",
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
    )
