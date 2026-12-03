# ADR-004: Initial Target Persona, Regional Defaults, and Language Scope

- **Status:** Accepted
- **Date:** 2026-12-02
- **Phase:** P0.1 / Gate G0

## Context and Problem

`IMPLEMENTATION_PLAN.md` requires regional defaults (country, currency, timezone, locale) and target voice/interaction languages to be defined early so date resolution, invoice handling, reminder quiet hours, and evaluation datasets are built without hardcoded assumptions. At the same time, the product must remain adaptable across SME industries and future international markets.

## Decision

1. **Initial Target Persona:** Small and medium-sized business (SME) owners and managers (across retail/e-commerce, services, small manufacturing, and professional services) who need help tracking commitments, cash flow, and operational decisions—kept industry-agnostic and configurable until a first pilot niche is validated.
2. **Initial Regional Defaults (Sri Lanka):** Configure via environment variables (`DEFAULT_COUNTRY=LK`, `DEFAULT_CURRENCY=LKR`, `DEFAULT_TIMEZONE=Asia/Colombo`, `DEFAULT_LOCALE=en-LK`), with per-user overrides stored in the `users` table (`timezone`, `locale`, `currency`).
3. **Initial Multilingual Scope:** Plan interaction for **English** (primary), **Sinhala** (`si`), and **Tamil** (`ta`), keeping language configuration centralized and treating STT, TTS, and multilingual text understanding as separate, independently evaluated capabilities.

## Alternatives Considered

1. **US/USD/English-only defaults**: simpler initially, but fails to reflect the actual pilot region and risks baking USD/US-timezone assumptions into invoice and date-resolution code.
2. **Vertical-specific workflows from Day 1**: risks over-fitting to one industry before pilot validation.

## Reasons for Selecting the Decision

- Grounds development and testing in real pilot constraints (LKR currency, `Asia/Colombo` timezone, trilingual context) while keeping all regional settings configurable rather than hardcoded.
- Preserves clean international expansion by storing timezone, locale, and currency per user and per invoice.

## Consequences and Limitations

- STT and LLM extraction quality for Sinhala and Tamil (including code-mixed Singlish/Tanglish) will require dedicated evaluation datasets (`eval/`) and careful provider selection before voice launch (`P6.5`, `P6.11`).
- Payment and legal compliance checks (e.g., Payer Radar legal review at Gate G7, Stripe/payment-gateway availability in LK) must be verified for the target region.

## Future Reconsideration Conditions

- Revisit when onboarding pilot users outside Sri Lanka, adding new supported languages, or specializing workflows for a validated primary SME vertical.
