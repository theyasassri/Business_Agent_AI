# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Added
- **P0.3:** FastAPI application skeleton (`create_app`), `pydantic-settings` configuration (`Settings`), structured JSON logging with `trace_id` propagation, standard `ErrorResponse` exception handlers, CORS, `RateLimitMiddleware`, `/health` and `/api/v1/health` endpoints, and 8 passing tests.
- **P0.2:** Local Docker infrastructure (`docker-compose.yml`, `.dockerignore`, `infra/docker/backend.Dockerfile`) with PostgreSQL 16 + `pgvector`, Redis 7, `backend`, `worker`, and `beat` services and healthchecks.
- **P0.1:** Monorepo directory layout (`backend/`, `web/`, `mobile/`, `eval/`, `research/`, `infra/`, `docs/adr/`).
- **P0.1:** Backend Python 3.12 + `uv` configuration (`backend/pyproject.toml`), `ruff`, `mypy`, `pytest`, `.pre-commit-config.yaml`, `Makefile`, `.env.example`, and smoke tests.
- Architecture Decision Records: `ADR-001` (monorepo), `ADR-002` (LLM abstraction), `ADR-003` (embedding model), `ADR-004` (regional & language defaults).
