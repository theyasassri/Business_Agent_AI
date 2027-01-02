# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Added
- **P1.5:** Reminder scheduler (`business_agent.agents.promise_tracker.reminders`, `business_agent.workers.celery_app`, `business_agent.workers.tasks`): `T-24h` / `T-2h` / `due` / `+1d_overdue` ladder, timezone-aware quiet hours, snooze support, Redis idempotent task locks, `docker-compose.yml` worker/beat wiring, and Postgres+Redis tests.
- **P1.4:** Promise lifecycle service (`state_machine.py`, `lifecycle.py`), `PromiseEvent` ORM model + Alembic RLS migration `0003_promise_events`, fuzzy + embedding deduplication, `/api/v1/promises` endpoints (`GET`, `POST`, `/{id}/confirm`, `PATCH`), and exhaustive transition + DB/API tests.
- **P1.3:** Promise annotation dataset & IAA tooling (`eval/data/promises/README.md`, `gold_v1.jsonl` with 20 verbatim-verified `en`/`si`/`ta` transcripts, `annotator_b_subset.jsonl` 10-item second-annotator subset, `eval/agreement.py` with Cohen's kappa and span F1, and dataset validation tests).
- **P1.2:** Promise extractor (`business_agent.agents.promise_tracker`, `business_agent.schemas.promises`, `promise_extract:v1` prompt) with `<UNTRUSTED_TEXT>` isolation, verbatim evidence-span verification, deterministic timezone-aware relative-date resolution (`resolve_due_date`), strength classification, and 10-transcript test suite.
- **P1.1:** Business Memory layer (`business_agent.memory`): semantic chunker with exact source offsets, E5-prefixed local/mock embedding providers (`intfloat/multilingual-e5-base`, dim `768`), hybrid `pgvector` + keyword + recency retrieval, `MemoryContext` builder, and Acme RLS retrieval test.
- **P0.8:** Evaluation harness skeleton (`eval/datasets.py`, `eval/metrics.py`, `eval/registry.py`, `eval/regression.py`, `eval/DATASETS.md`), `Makefile` `eval-smoke` target, CI coverage of `eval/`, and unit tests.
- **P0.7:** GitHub Actions CI workflow (`.github/workflows/ci.yml`) running `ruff` lint/format, `mypy`, `alembic upgrade head`, `pytest` against PostgreSQL 16 (`pgvector`) and Redis 7 service containers, and `pip-audit` vulnerability scanning.
- **P0.6:** Provider-agnostic `LLMClient` (`MockLLMProvider` + `GeminiLLMProvider` REST adapter), versioned `PromptRegistry` (`json_repair:v1`), Pydantic structured-output repair/retry/fail-safe loop, response caching, env-driven model routing, `llm_calls` persistence, and `ADR-002` update.
- **P0.5:** JWT access + refresh token rotation (`pwdlib[argon2]`, `pyjwt`), `0002_auth_refresh_tokens` Alembic migration with RLS, Google OAuth minimal-scope callback, `/api/v1/me/export`, `DELETE /api/v1/me`, `AuditLogMiddleware`, and full auth integration tests.
- **P0.4:** SQLAlchemy 2 ORM models (Section 5 core tables with `vector(EMBEDDING_DIMENSION)` HNSW index), Alembic migration `0001_core_tables_and_rls`, PostgreSQL `FORCE ROW LEVEL SECURITY` with non-superuser `cos_app` role, user-scoped repositories, and live RLS isolation test.
- **P0.3:** FastAPI application skeleton (`create_app`), `pydantic-settings` configuration (`Settings`), structured JSON logging with `trace_id` propagation, standard `ErrorResponse` exception handlers, CORS, `RateLimitMiddleware`, `/health` and `/api/v1/health` endpoints, and 8 passing tests.
- **P0.2:** Local Docker infrastructure (`docker-compose.yml`, `.dockerignore`, `infra/docker/backend.Dockerfile`) with PostgreSQL 16 + `pgvector`, Redis 7, `backend`, `worker`, and `beat` services and healthchecks.
- **P0.1:** Monorepo directory layout (`backend/`, `web/`, `mobile/`, `eval/`, `research/`, `infra/`, `docs/adr/`).
- **P0.1:** Backend Python 3.12 + `uv` configuration (`backend/pyproject.toml`), `ruff`, `mypy`, `pytest`, `.pre-commit-config.yaml`, `Makefile`, `.env.example`, and smoke tests.
- Architecture Decision Records: `ADR-001` (monorepo), `ADR-002` (LLM abstraction), `ADR-003` (embedding model), `ADR-004` (regional & language defaults).
