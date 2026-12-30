"""Tests for P0.6 LLM client: routing, prompts, repair/retry, Gemini REST, and llm_calls."""

import json
import os
import uuid

import httpx
import pytest
from pydantic import BaseModel
from sqlalchemy import create_engine, delete, select, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker

from business_agent.config import Settings, get_settings
from business_agent.core.errors import AppError
from business_agent.core.logging import set_trace_id
from business_agent.database import LLMCall
from business_agent.llm import (
    GeminiLLMProvider,
    LLMClient,
    LLMProviderError,
    LLMRequest,
    MockLLMProvider,
    PromptRegistry,
    StructuredOutputError,
    create_llm_provider,
    resolve_model,
)


class _SampleOutput(BaseModel):
    title: str
    count: int


def test_model_routing_and_factory() -> None:
    """Model routing resolves from env vars and rejects unconfigured real providers."""
    mock_settings = Settings(ENV="test", LLM_PROVIDER="mock")
    assert resolve_model("main", mock_settings) == "mock-main"
    assert resolve_model("fast", mock_settings) == "mock-fast"
    assert isinstance(create_llm_provider(mock_settings), MockLLMProvider)

    gemini_settings = Settings(
        ENV="test",
        LLM_PROVIDER="gemini",
        GEMINI_API_KEY="test-key",
        LLM_MODEL_MAIN="gemini-main-test",
        LLM_MODEL_FAST="gemini-fast-test",
        LLM_MODEL_JUDGE="",
    )
    assert resolve_model("main", gemini_settings) == "gemini-main-test"
    assert resolve_model("fast", gemini_settings) == "gemini-fast-test"
    assert resolve_model("judge", gemini_settings) == "gemini-main-test"
    assert isinstance(create_llm_provider(gemini_settings), GeminiLLMProvider)

    missing_model = Settings(ENV="test", LLM_PROVIDER="gemini", GEMINI_API_KEY="k")
    with pytest.raises(LLMProviderError):
        resolve_model("main", missing_model)


def test_prompt_registry_loads_and_caches() -> None:
    """PromptRegistry loads versioned prompts and raises AppError for unknown prompts."""
    registry = PromptRegistry()
    tpl = registry.get("json_repair", "v1")
    assert tpl.version_tag == "json_repair:v1"
    assert "JSON" in tpl.content
    assert registry.get("json_repair", "v1") is tpl

    with pytest.raises(AppError):
        registry.get("nonexistent_prompt", "v99")


def test_structured_output_repair_retry_fail_safe_and_cache() -> None:
    """Validation handles fences, repairs once, retries once, fails safe, and caches."""
    # 1. Markdown fences stripped + cache hit avoids second provider call
    fenced_provider = MockLLMProvider(responses=['```json\n{"title": "ok", "count": 2}\n```'])
    client = LLMClient(settings=Settings(ENV="test", LLM_PROVIDER="mock"), provider=fenced_provider)
    out1 = client.generate_structured(
        _SampleOutput,
        system_prompt="sys",
        user_prompt="user",
        agent="test_agent",
        prompt_version="test:v1",
        cache_key="k1",
    )
    out2 = client.generate_structured(
        _SampleOutput,
        system_prompt="sys",
        user_prompt="user",
        agent="test_agent",
        prompt_version="test:v1",
        cache_key="k1",
    )
    assert out1 == _SampleOutput(title="ok", count=2)
    assert out2 == out1
    assert len(fenced_provider.calls) == 1

    # 2. Repair once succeeds
    repair_provider = MockLLMProvider(responses=["not-json", '{"title": "repaired", "count": 3}'])
    repair_client = LLMClient(
        settings=Settings(ENV="test", LLM_PROVIDER="mock"), provider=repair_provider
    )
    repaired = repair_client.generate_structured(
        _SampleOutput,
        system_prompt="sys",
        user_prompt="user",
        agent="test_agent",
        prompt_version="test:v1",
    )
    assert repaired == _SampleOutput(title="repaired", count=3)
    assert len(repair_provider.calls) == 2

    # 3. Repair fails, retry once succeeds
    retry_provider = MockLLMProvider(
        responses=['{"title": "bad"}', "still-bad", '{"title": "retried", "count": 5}']
    )
    retry_client = LLMClient(
        settings=Settings(ENV="test", LLM_PROVIDER="mock"), provider=retry_provider
    )
    retried = retry_client.generate_structured(
        _SampleOutput,
        system_prompt="sys",
        user_prompt="user",
        agent="test_agent",
        prompt_version="test:v1",
    )
    assert retried == _SampleOutput(title="retried", count=5)
    assert len(retry_provider.calls) == 3

    # 4. All three attempts invalid -> fail safe (StructuredOutputError)
    fail_provider = MockLLMProvider(responses=["bad1", "bad2", "bad3"])
    fail_client = LLMClient(
        settings=Settings(ENV="test", LLM_PROVIDER="mock"), provider=fail_provider
    )
    with pytest.raises(StructuredOutputError):
        fail_client.generate_structured(
            _SampleOutput,
            system_prompt="sys",
            user_prompt="user",
            agent="test_agent",
            prompt_version="test:v1",
        )
    assert len(fail_provider.calls) == 3


def test_gemini_provider_rest_contract_and_errors() -> None:
    """GeminiLLMProvider sends expected REST payload/headers and maps errors cleanly."""
    captured: dict[str, object] = {}

    def _handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["api_key_header"] = request.headers.get("x-goog-api-key")
        captured["body"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {"content": {"role": "model", "parts": [{"text": '{"title":"g","count":1}'}]}}
                ],
                "usageMetadata": {"promptTokenCount": 12, "candidatesTokenCount": 7},
                "modelVersion": "gemini-test-v1",
            },
        )

    http_client = httpx.Client(transport=httpx.MockTransport(_handler))
    provider = GeminiLLMProvider(api_key="secret-gem-key", http_client=http_client)
    resp = provider.generate(
        LLMRequest(system_prompt="be concise", user_prompt="hello", temperature=0.2),
        model="gemini-test",
    )

    assert captured["api_key_header"] == "secret-gem-key"
    assert str(captured["url"]).endswith("/models/gemini-test:generateContent")
    body = captured["body"]
    assert isinstance(body, dict)
    assert body["systemInstruction"] == {"parts": [{"text": "be concise"}]}
    assert body["generationConfig"]["responseMimeType"] == "application/json"
    assert resp.input_tokens == 12
    assert resp.output_tokens == 7
    assert resp.model == "gemini-test-v1"

    def _error_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, json={"error": {"message": "rate limit"}})

    err_provider = GeminiLLMProvider(
        api_key="secret-gem-key",
        http_client=httpx.Client(transport=httpx.MockTransport(_error_handler)),
    )
    with pytest.raises(LLMProviderError):
        err_provider.generate(
            LLMRequest(system_prompt="s", user_prompt="u"),
            model="gemini-test",
        )


def test_llm_calls_persisted_to_postgres() -> None:
    """LLMClient logs each call with trace_id, tokens, model, and valid_output to llm_calls."""
    db_url = os.environ.get("TEST_DATABASE_URL") or get_settings().DATABASE_URL
    engine = create_engine(db_url, pool_pre_ping=True)
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except OperationalError as exc:
        pytest.skip(f"PostgreSQL test database not reachable: {exc}")

    session_factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    trace = f"llm-trace-{uuid.uuid4().hex[:8]}"
    provider = MockLLMProvider(responses=['{"title": "logged", "count": 9}'])
    client = LLMClient(
        settings=Settings(ENV="test", LLM_PROVIDER="mock"),
        provider=provider,
        session_factory=session_factory,
    )

    set_trace_id(trace)
    try:
        result = client.generate_structured(
            _SampleOutput,
            system_prompt="sys",
            user_prompt="extract this",
            agent="promise_tracker",
            prompt_version="extract:v1",
        )
        assert result == _SampleOutput(title="logged", count=9)
    finally:
        set_trace_id(None)

    with session_factory() as db:
        rows = db.execute(select(LLMCall).where(LLMCall.trace_id == trace)).scalars().all()
        assert len(rows) == 1
        assert rows[0].agent == "promise_tracker"
        assert rows[0].prompt_version == "extract:v1"
        assert rows[0].model == "mock-main"
        assert rows[0].valid_output is True
        db.execute(delete(LLMCall).where(LLMCall.trace_id == trace))
        db.commit()
