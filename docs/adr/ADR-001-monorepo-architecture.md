# ADR-001: Monorepo Architecture with `backend/` Package Root

- **Status:** Accepted
- **Date:** 2026-12-02
- **Phase:** P0.1

## Context and Problem

Initial project bootstrapping (`uv init`) placed `pyproject.toml`, `.python-version`, and `src/` at the repository root. However, `IMPLEMENTATION_PLAN.md` (Appendix A) specifies a multi-surface product comprising a Python backend, a Next.js web PWA (`web/`), a Flutter mobile app (`mobile/`), an evaluation harness (`eval/`), research notebooks (`research/`), infrastructure definitions (`infra/`), and documentation (`docs/`). Keeping Python tooling and source files at the repository root creates coupling and path collisions with frontend, mobile, and deployment tooling.

## Decision

Adopt a monorepo structure where the Python 3.12 backend lives exclusively inside `backend/` (`backend/pyproject.toml`, `backend/uv.lock`, `backend/.python-version`, `backend/src/business_agent/`, `backend/tests/`), alongside sibling top-level directories `web/`, `mobile/`, `eval/`, `research/`, `infra/`, and `docs/adr/`. Use `uv` for Python dependency and environment management.

## Alternatives Considered

1. **Root-level Python package** (`src/` and `pyproject.toml` at repo root): simpler for a Python-only repo, but mixes Python virtualenvs and build artifacts with `web/` and `mobile/` toolchains.
2. **Separate repositories (polyrepo)** for backend, web, and mobile: adds cross-repo versioning friction for shared API contracts, schemas, and evaluation scripts during early-stage development.

## Reasons for Selecting the Decision

- Clean separation of language toolchains (`uv`/Python in `backend/`, Node in `web/`, Flutter in `mobile/`).
- Aligns with `IMPLEMENTATION_PLAN.md` Appendix A while establishing a clear `business_agent` package namespace (`config/`, `agents/`, `tools/`, `services/`, `database/`, `api/`, `llm/`).
- Keeps shared specs, ADRs, evaluation datasets, and Docker/CI configuration in one versioned repository.

## Consequences and Limitations

- Backend commands (`uv sync`, `pytest`, `ruff`, `mypy`) must be executed from `backend/` (abstracted via root `Makefile` targets).
- CI workflows must scope path triggers and working directories per component.

## Future Reconsideration Conditions

- Revisit if team scale or release cadence requires independent repository access controls or separate deployment lifecycles for `mobile/` or `web/`.
