# ADR-002: Provider-Agnostic LLM Abstraction

- **Status:** Accepted
- **Date:** 2026-12-02
- **Phase:** P0.1 / P0.6

## Context and Problem

`IMPLEMENTATION_PLAN.md` specifies Anthropic models as initial defaults, while real-world operation requires flexibility to route, evaluate, or switch between LLM providers (Anthropic, OpenAI, Google Gemini) without rewriting agent business logic or hardcoding SDK calls and model IDs.

## Decision

Implement a provider-agnostic LLM abstraction under `backend/src/business_agent/llm/` (`base.py`, `factory.py`, `client.py`, `prompts.py`, `providers/`) driven by environment configuration (`LLM_PROVIDER`, `GEMINI_API_KEY`, `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `LLM_MODEL_MAIN`, `LLM_MODEL_FAST`, `LLM_MODEL_JUDGE`). Implement **`mock`** (offline deterministic tests/CI) and **`gemini`** (Google AI Studio / Gemini REST API, zero-cost free-tier option for development) as the initial functional providers, keep provider-specific SDK/HTTP code isolated in `providers/`, and validate all structured outputs against Pydantic schemas with repair/retry/fail-safe handling. Do not implement unused provider adapters prematurely.

## Alternatives Considered

1. **Direct Anthropic SDK calls inside agents**: faster initially, but couples every agent to Anthropic-specific request/response types and complicates multi-provider evaluation or failover.
2. **Heavy third-party unified wrapper as a hard dependency across agents**: still requires an internal contract for prompt versioning, cost/token logging (`llm_calls`), Pydantic schema repair, and offline mock testing.

## Reasons for Selecting the Decision

- Keeps application agents decoupled from vendor SDKs.
- Supports offline deterministic testing via a mock LLM implementation of the same interface.
- Centralizes token/cost accounting, prompt versioning, timeout enforcement, and schema validation in one layer.
- Makes adding OpenAI and Gemini adapters straightforward when needed.

## Consequences and Limitations

- Provider-specific features (such as provider-native prompt caching headers or tool-use nuances) must be normalized behind the common interface or passed via optional capability flags.
- Initial runtime support is limited to Anthropic until OpenAI/Gemini adapters are explicitly added.

## Future Reconsideration Conditions

- Revisit when adding OpenAI or Gemini adapters (e.g., for cost optimization, regional availability, or `LLM_MODEL_JUDGE` cross-model evaluation), or if LangGraph/SDK evolution warrants adopting a standard adapter layer.
