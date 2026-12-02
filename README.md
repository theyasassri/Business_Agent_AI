# Chief of Staff AI

**An autonomous business assistant for freelancers, consultants and small agencies that finds clients, tracks every promise, protects cash flow, saves time - and proves you are reliable.**

> **Status:** Planning complete, implementation not started. Build order lives in [`IMPLEMENTATION_PLAN.md`](./IMPLEMENTATION_PLAN.md).
> **Spec version:** 2.1 (Proposal v2.0 + Commitment Calibration Layer) | **Date:** 2 Dec 2026
> **Architecture:** multi-agent system | shared Business Memory | human-in-the-loop on every outbound action

```
Find client -> prepare meeting -> capture promises -> forecast & commit -> follow up -> invoice & get paid -> prove reliability
```

---

## Table of contents

1. [Why this exists](#1-why-this-exists)
2. [What is unique](#2-what-is-unique)
3. [Feature overview](#3-feature-overview)
4. [The agents and their roles](#4-the-agents-and-their-roles)
5. [How it works](#5-how-it-works)
6. [Architecture](#6-architecture)
7. [Tech stack](#7-tech-stack)
8. [Repository structure](#8-repository-structure)
9. [Quick start (development)](#9-quick-start-development)
10. [Configuration](#10-configuration)
11. [Usage examples](#11-usage-examples)
12. [Trust Layer in detail](#12-trust-layer-in-detail)
13. [Mobile apps](#13-mobile-apps)
14. [Security, privacy and safety](#14-security-privacy-and-safety)
15. [Evaluation and research](#15-evaluation-and-research)
16. [Roadmap](#16-roadmap)
17. [Business model](#17-business-model)
18. [Honest notes: what is ordinary or risky](#18-honest-notes-what-is-ordinary-or-risky)
19. [Contributing](#19-contributing)
20. [Instructions for AI coding agents](#20-instructions-for-ai-coding-agents)
21. [License and disclaimer](#21-license-and-disclaimer)

---

## 1. Why this exists

Freelancers and small agencies rarely lose money because they lack skill. They lose it to operational leaks:

| Leak | Consequence |
|---|---|
| Forgotten promises ("I will send the quote Friday") | Lost trust, lost repeat work |
| Cold, unexplained lead generation | Low reply rates, damaged reputation |
| Late invoices and cash gaps | Most small-business failures are cash-flow timing |
| Energy-blind calendars | Fragmented deep work |
| Disconnected tools (CRM, calendar, email, invoices) | No single memory linking people, promises, meetings and money |
| No proof of reliability and no visibility into client payment behaviour | Providers learn a client pays 90 days late only after the work is done |

Chief of Staff AI closes the loop **find client -> serve client -> get paid -> prove it**, using one shared Business Memory and specialist agents.

## 2. What is unique

Competitive scan performed 2 Dec 2026 (re-verify before launch). Commitment trackers, meeting notetakers, scope-creep detectors and estimate-calibration apps already exist. This project's edge is the combination below.

### 2.1 Commitment Calibration Layer (new in spec v2.1)

> *Every tool tracks the promises you made. This one tells you whether you should make them, and proves you keep them.*

| Part | What it does |
|---|---|
| **A. Promise Forecaster ("Say before you promise")** | At the moment you are about to commit, returns a calibrated delivery interval ("80 % likely by Thu, 95 % by Mon"), a safe-to-promise date, a capacity check against your calendar and open load, the drivers behind the estimate, and suggested wording. Uses your own history, shrinkage priors for new users, and conformal prediction for coverage guarantees. |
| **B. Calibrated Reliability Score** | On-time rate alone can be gamed by padding deadlines. The score combines on-time rate, **slack ratio** (padding detector) and **calibration** (Brier, ECE, interval coverage). Padding and over-promising are both penalised. |
| **C. Ball-in-Court Attribution** | Tracks who is blocking a promise (me / client / third party) from message timestamps. Reliability is shown raw and client-delay-adjusted; client feedback latency becomes a "Client Responsiveness" signal in Payer Radar. Timestamps and durations only, never opinions. |

### 2.2 The Trust Layer (from the proposal, strengthened)

- **Reliability Passport:** verifiable, shareable proof of delivery built from logs, with a tamper-evident hash chain, signed snapshots and **evidence tiers** (self-reported -> system-observed -> client-confirmed -> payment-verified).
- **Client Payment Radar:** opt-in, anonymised, aggregated payment-timing bands (Fast / Average / Slow / High risk) with confidence, shown only when enough independent reports exist.

## 3. Feature overview

| # | Feature | Module / agent | Output |
|---|---|---|---|
| 1 | Explainable lead discovery and scoring | Lead Scout | Ranked leads with cited reasons and drafted first message |
| 2 | Warm-lead mode (dormant clients, past leads, user-supplied lists) | Lead Scout Lite | Leads without any scraping |
| 3 | Meeting brief (history, open promises, **open invoices**, goals) | Meeting Agent | One-page brief 30 min before a meeting |
| 4 | Post-meeting extraction (decisions, promises, follow-ups) | Meeting Agent | Decision log + structured promises |
| 5 | Promise ledger: promises by me **and to me** | Promise Tracker | Status, reminders, overdue alerts |
| 6 | Reminder ladder with snooze and quiet hours | Promise Tracker | T-24h, T-2h, due, +1 day |
| 7 | Follow-up and nudge drafts | Promise Tracker | Drafts in approval inbox |
| 8 | Pre-commit forecast and safe date | Calibration Engine | Interval + capacity check + wording |
| 9 | Ball-in-Court dependency tracking | Calibration Engine | Delay by party, evidence timestamps |
| 10 | Invoice tracking and ingestion (manual, CSV, PDF, Stripe/Xero) | Cash Guardian | Clean invoice ledger |
| 11 | Late-payment prediction (survival analysis, handles unpaid invoices) | Cash Guardian | Invoice risk score |
| 12 | Probabilistic cash-flow forecast | Cash Guardian | P10/P50/P90 balance bands, shortfall date |
| 13 | Polite payment reminders (tone ladder) | Cash Guardian | Approval-gated drafts |
| 14 | Daily plan with protected focus time and buffers | Time Planner Lite | DayPlan, conflicts, calendar proposals |
| 15 | Reliability Passport (page, PDF, signed, verifiable) | Trust Layer | Shareable profile |
| 16 | Counterparty one-click confirmation | Trust Layer | Highest-quality evidence + viral loop |
| 17 | Client Payment Radar with consent, thresholds, disputes | Trust Layer | Payer band + confidence |
| 18 | Approval inbox for every outbound action | Approval service | Approve / edit / reject |
| 19 | Voice-note capture with transcription | Ingestion | Promises from voice notes, multilingual |
| 20 | Share-sheet capture (text, email, screenshots) | Ingestion | Extraction from any app |
| 21 | Today view and home-screen widget | Mobile / Web | Plan, promises, meetings, expected payments |
| 22 | Push reminders | Notification service | Deadlines, briefs, overdue invoices |
| 23 | Chat interface | Telegram bot | Fast, free, mobile-first |
| 24 | Web dashboard and installable PWA | Next.js | Approvals, analytics, evaluation |
| 25 | Android and iPhone apps, offline-first | Flutter | One codebase, local cache, background sync |
| 26 | Plans, entitlements, lookups quotas | Billing | Free / Pro / Business |
| 27 | Evaluation dashboard and regression suite | Eval harness | Public metrics |
| 28 | One-click data export and delete | Governance | GDPR-style user rights |

## 4. The agents and their roles

| Agent | Role in one line | Triggered by | Key tools | Structured output |
|---|---|---|---|---|
| **Orchestrator** | Single entry point: classifies intent, loads memory, routes to specialists, enforces policy, runs the approval gate | Message, webhook, schedule | Router, memory retriever, approval queue | Plan + selected agents |
| **Promise Tracker** | Maintains the commitment ledger, reminds, drafts follow-ups | Extraction events, daily check, due dates | Scheduler, email drafter, memory writer | `Promise {owner, counterparty, due, strength, status, evidence}` |
| **Meeting Agent** | Briefs you before meetings, extracts decisions and promises after | 30 min before / after meeting | Calendar API, transcript parser, memory retriever | `Brief {history, open items, invoices, goals}`; `Meeting {decisions[], promises[]}` |
| **Calibration Engine** *(new)* | Forecasts whether a promise is realistic, tracks who is blocking, scores calibrated reliability | `/promise`, drafts, resolutions, nightly | Forecaster, conformal calibrator, dependency detector | `PromiseForecast`, `CalibrationReport`, `DependencyEvent` |
| **Cash Guardian** | Tracks invoices, predicts late payers, projects cash, drafts reminders | Daily, invoice/payment change | Invoice store, survival model, Monte Carlo forecaster | `InvoiceRisk`, `CashForecast` |
| **Time Planner Lite** | Builds the daily plan around deadlines, meetings, focus time | Each morning, schedule change | Calendar API, constraint scheduler, task store | `DayPlan {blocks[], conflicts[]}` |
| **Lead Scout** | Finds and explains warm leads, drafts a context-aware first message | Daily scan, on request | Licensed news/job APIs, enrichment, scoring function | `Lead {company, signals, score, reasons[], draft}` |
| **Trust Layer** | Turns logs into a verifiable Passport and aggregates payer timing into the Radar | Events, consent, lookups, disputes | Hash-chain service, signer, aggregation job | `Passport`, `PayerBand` |

**Supporting services (not agents):** Ingestion, Approval, Guardrail, Notification, Entitlement/Billing, Evaluation harness.

**Design principles**
- Structured outputs everywhere (Pydantic-validated; repair -> retry -> fail safe).
- Grounded generation: drafts and briefs cite memory records and sources.
- Least privilege: each agent gets only the tools and data it needs.
- Deterministic where possible: scoring, forecasting, scheduling, aggregation run as code and statistical models; the LLM handles language and judgement.
- Human approval for every outbound action. There is no auto-send in the MVP.

## 5. How it works

```mermaid
sequenceDiagram
  participant U as User
  participant C as Client (Telegram / PWA / App)
  participant O as Orchestrator
  participant A as Specialist Agent
  participant M as Business Memory
  participant G as Approval Gate
  U->>C: "I'll send Acme the draft by Friday"
  C->>O: message / voice note
  O->>O: sanitize (untrusted content tagged, PII redacted)
  O->>M: load context (promises, invoices, calendar load)
  O->>A: route to Calibration Engine + Promise Tracker
  A-->>O: forecast (80% by Thu, 95% by Mon) + candidate promise
  O->>G: draft reply with safe date
  G->>U: approve / edit / reject
  U->>G: approve
  G->>M: write promise, forecast, audit trail
  Note over M: Later: outcome recorded -> recalibration -> Passport event
```

**Request flow:** trigger -> sanitize -> classify intent -> load context -> select agents -> execute tools -> validate schemas -> policy check -> approval gate -> execute -> write back -> notify.

**Learning loop:** outcomes (reply received, invoice paid, promise completed) update memory, recalibrate forecasts and feed evaluation.

## 6. Architecture

```
INTERFACES      Mobile App (Flutter) | Telegram Bot | Web Dashboard / PWA (Next.js)
GATEWAY         FastAPI: Auth (JWT/OAuth), Webhooks, Rate limits, Audit log
ORCHESTRATION   LangGraph + Claude API: intent routing, planning, tool calling, approval gate
AGENTS          Promise Tracker | Meeting | Calibration | Cash Guardian | Time Planner | Lead Scout | Trust Layer
MEMORY          PostgreSQL (deals, promises, invoices) | pgvector (emails, notes, transcripts) | Redis + Celery (queue, cache, reminders)
INTEGRATIONS    Gmail | Google Calendar | News / Job APIs | Invoice data | Speech-to-text
```

Layers are independently developable and testable. Radar data lives in a **separate schema** with a restricted DB role.

## 7. Tech stack

| Layer | Technology |
|---|---|
| Language / API | Python 3.12, FastAPI, Pydantic |
| LLM | Claude API (tool use, structured output). Defaults: `claude-sonnet-5-5` (main), `claude-haiku-5-5` (fast routing), `claude-opus-5-5` (evaluation judge). Configurable via env; verify current model IDs. |
| Agent framework | LangGraph (stateful graphs, Postgres checkpointer, human-approval interrupts) |
| Database | PostgreSQL 16 + pgvector, SQLAlchemy 2, Alembic, row-level security |
| Queue / scheduling | Redis + Celery + Celery Beat (no APScheduler) |
| Statistics / ML | scikit-learn, lifelines (survival), statsmodels/quantile regression, MAPIE or custom conformal, OR-Tools (scheduler); XGBoost only after enough real data |
| Embeddings | Sentence-transformers or hosted embedding API (decided at Gate G0) |
| Speech | Whisper or hosted multilingual STT |
| Web | Next.js, Tailwind, Recharts, installable PWA |
| Mobile | Flutter (Riverpod, Drift/SQLite, secure storage, FCM/APNs, `home_widget`) |
| Billing | Stripe or Lemon Squeezy (web), RevenueCat (Google Play / App Store) |
| Chat | Telegram Bot API (WhatsApp out of MVP) |
| Integrations | Google Calendar and Gmail APIs (OAuth 2.0, minimal scopes) |
| DevOps | Docker, GitHub Actions, Fly.io / Railway |
| Observability | OpenTelemetry (+ LangSmith optional), Sentry |

## 8. Repository structure

```
chief-of-staff-ai/
  README.md
  IMPLEMENTATION_PLAN.md
  docker-compose.yml  .env.example  Makefile  CHANGELOG.md
  backend/            FastAPI app, agents, memory, guardrails, workers, tests
  web/                Next.js PWA + dashboard
  mobile/             Flutter app
  bots/telegram/      Telegram bot (or inside backend/tools)
  eval/               datasets, metrics, harness, results
  research/           preregistration, notebooks, reports
  infra/              Dockerfiles, deploy config, workflows
  docs/               architecture, ADRs, legal, prompts
```

Full tree: see `IMPLEMENTATION_PLAN.md`, Appendix A.

## 9. Quick start (development)

> These commands become valid after Phase 0 of the implementation plan. Until then the repo contains only documentation.

**Prerequisites:** Docker + Docker Compose, Python 3.12 (uv or poetry), Node 20+, Flutter SDK (for mobile), an Anthropic API key, a Telegram bot token, a Google Cloud project (OAuth client).

```bash
git clone <your-repo-url> chief-of-staff-ai && cd chief-of-staff-ai
cp .env.example .env            # fill in keys (see Configuration)
docker compose up -d            # postgres+pgvector, redis, backend, worker, beat
make migrate                    # alembic upgrade head
make seed                       # demo user, sample promises, invoices
make test                       # unit + integration (uses mock LLM)
make dev                        # backend with reload on :8000
cd web && npm install && npm run dev      # PWA on :3000
```

Telegram webhook (local): expose the backend with a tunnel and set `TELEGRAM_WEBHOOK_SECRET`; then message `/start` to your bot.

Run evaluations: `make eval` (writes JSON results per git SHA to `eval/results/`).

## 10. Configuration

| Variable | Purpose |
|---|---|
| `ANTHROPIC_API_KEY` | LLM access |
| `LLM_MODEL_MAIN`, `LLM_MODEL_FAST`, `LLM_MODEL_JUDGE` | Model routing |
| `DATABASE_URL`, `REDIS_URL` | Infrastructure |
| `JWT_SECRET` | Auth tokens |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | Gmail / Calendar OAuth |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_WEBHOOK_SECRET` | Chat interface |
| `EMBEDDING_MODEL`, `EMBEDDING_DIM`, `STT_PROVIDER` | Memory and voice |
| `RADAR_HMAC_SECRET` | Payer key hashing (never commit) |
| `PASSPORT_SIGNING_KEY` | Ed25519 key for Passport snapshots |
| `STRIPE_*`, `REVENUECAT_WEBHOOK_SECRET` | Billing |
| `FEATURE_RADAR_ENABLED` | Off until legal sign-off and report thresholds |
| `FEATURE_LEAD_SCOUT_FULL` | Enables signal monitoring beyond Lite mode |
| `MONTHLY_LLM_BUDGET_USD_*` | Per-plan cost caps |

Complete list: `IMPLEMENTATION_PLAN.md`, Appendix C.

## 11. Usage examples

**Telegram**

| Command / message | Result |
|---|---|
| `/promise Send Acme the revised quote` | Forecast card: interval, safe date, capacity check, suggested wording |
| `/today` | Plan, promises due, meetings, expected payments |
| `/approvals` | Pending drafts with approve / edit / reject buttons |
| `/done <id>` · `/snooze <id> 2d` | Update a promise |
| Voice note | Transcript for correction, then candidate promises |
| "What did I promise Acme and have they paid?" | Cited answer combining Promise Tracker + Cash Guardian |

**API (illustrative)**

```bash
# Forecast a promise before committing
curl -X POST /api/v1/forecast/promise -H "Authorization: Bearer $TOKEN" \
  -d '{"text":"I will deliver the landing page draft","counterparty":"acme.com"}'

# Cash forecast
curl /api/v1/cash/forecast?horizon_days=60 -H "Authorization: Bearer $TOKEN"

# Verify a Passport snapshot
curl -X POST /api/v1/passport/verify -d '{"slug":"jane-dev"}'
```

Full endpoint list: `IMPLEMENTATION_PLAN.md`, Section 6.

## 12. Trust Layer in detail

### Reliability Passport
- Every promise, deadline and invoice produces an event (kept on time, late, delivered, paid).
- Events are stored in an **append-only, hash-chained log**; snapshots are **Ed25519-signed**; anyone can verify a Passport.
- **Evidence tiers:** T0 self-reported - T1 system-observed (email/calendar timestamps) - T2 counterparty-confirmed (client clicked a confirmation link) - T3 payment-verified (Stripe/Xero).
- Metrics: on-time rate, response time, invoice follow-through, calibrated reliability (slack ratio, Brier, ECE), raw vs client-delay-adjusted.
- The user controls what is public; shareable as link, QR and PDF; expiry and revocation supported.

### Client Payment Radar
- **Opt-in** contribution of timing facts only (days past due, payment terms, month). No names, no free text.
- Payers identified by a keyed hash of normalised domain or registration ID; ambiguous matches go to a review queue.
- A result is shown only with **>= 5 independent reporters**, contribution caps, outlier trimming and shrinkage; bands are based on **days past due**, not raw days-to-pay.
- **Dispute process:** payer verifies via domain email, result is suppressed during review, decision logged.
- **Cold start:** feature stays off until thresholds are met; early value comes from Promise Tracker, Calibration and Passport.
- **Legal review per country is required before launch** (data protection, defamation, credit-reporting rules, especially for sole traders).

## 13. Mobile apps

One Flutter codebase for Android and iPhone, talking to the same FastAPI backend over REST and WebSocket.

| Feature | Description |
|---|---|
| Voice-note capture | Record or share a voice note; transcribe (multilingual); correct; extract promises |
| Share-sheet capture | Send text, emails, screenshots from any app |
| Today view + widget | Plan, promises due, meetings, expected payments |
| Approval inbox | Swipe to approve, edit, reject drafts |
| Push reminders | Promise deadlines, meeting briefs 30 min before, overdue invoices |
| Passport sharing | Two-tap link/PDF/QR |
| Payer check | Look up a prospective client before replying |
| Offline-first | Local SQLite cache, outbox queue, background sync |
| Security | Keychain/Keystore, biometric lock, encrypted local storage |

Platform limits: other apps' messages and calls cannot be read freely on either platform; capture is designed around explicit user actions (share sheet, in-app recording). Verify current store fees and billing rules before launch.

**Low-cost launch path:** web PWA (installable on iPhone) + Android internal/direct build -> first paying users -> pay store fees -> publish to Google Play and App Store.

## 14. Security, privacy and safety

- **Human approval for all outbound actions** and any financial action. The agent never sends on its own in the MVP.
- OAuth with minimal scopes; tokens encrypted at rest; refresh handled server-side; per-user data isolation (row-level security).
- Encryption in transit and at rest; PII redaction before LLM calls where feasible; one-click export and delete.
- **Prompt-injection defence:** email, web and transcript content are untrusted data, never instructions; per-agent tool allowlists; approval gate cannot be bypassed by content.
- Trust Layer safeguards: opt-in reporting, aggregation thresholds, facts-only data, dispute process, no raw client names shown to other users, separate schema/role for Radar.
- Full audit trail: every agent decision, source and approval logged with a trace ID.
- Compliance awareness: email outreach rules (opt-out, no mass scraping), local data-protection law, Gmail restricted-scope verification.

## 15. Evaluation and research

Evaluation is a core differentiator. Every module has a measurable target tested on labelled or real consented data.

| Module | Metric | Target |
|---|---|---|
| Promise extraction | F1 (owner, due date reported separately) on 50 annotated transcripts | > 0.85 |
| Voice capture | Promise F1 on voice notes in 2-3 languages (+ WER) | > 0.80 |
| Forecaster | Interval coverage vs nominal; lateness vs control | Within +/-5 pts at 80/90/95 % |
| Calibrated reliability | Predictive validity vs raw on-time rate; gaming resistance | Beats raw OTR; padding not rewarded |
| Ball-in-Court | F1 on labelled threads | > 0.75 |
| Cash Guardian | AUC, C-index, forecast MAE vs naive baseline | AUC > 0.75 |
| Payer Radar | Band vs realised days past due | Correlation > 0.5 when launched |
| Lead Scout | Precision@10 on 100 labelled leads; reason faithfulness | P@10 > 0.6; faithfulness 100 % |
| Time Planner | Protected focus time | +20 % vs baseline |
| Draft quality | Human rating (1-5) | > 4.0 |
| Security | Unapproved outbound actions under injection suite | 0 |
| System | p95 latency, cost per task, failure rate | < 10 s, budgeted, < 1 % |

**Research questions:** RQ1 does the Forecaster reduce lateness and padding; RQ2 do conformal intervals reach nominal coverage on real data; RQ3 is calibrated reliability more predictive and harder to game than raw on-time rate; RQ4 how accurate is Ball-in-Court detection and is client-adjustment fair.

**Practices:** pre-registered hypotheses, no headline results on synthetic data, baselines for every model, time-ordered splits, effect sizes with confidence intervals, regression suite on every prompt/model change, adversarial tests, public evaluation dashboard. Details: `IMPLEMENTATION_PLAN.md`, Section 8.

## 16. Roadmap

| Week | Phase | Focus |
|---|---|---|
| 0 | P0 | Foundation, tooling, decision gate G0 |
| 1 | P1 | Memory, Promise Tracker, Telegram, approval core |
| 2 | P2 | Orchestrator, Meeting Agent, Time Planner Lite, web approval inbox, guardrails |
| 3 | P3 | Cash Guardian + invoice ingestion |
| 4 | P4 | **Calibration Layer + reliability log + Passport** (gate G4: demo-readiness) |
| 5 | P5 | Lead Scout (Lite first, then signals) |
| 6 | P6 | Flutter apps, voice, share-sheet, push |
| 7 | P7 | Payer Radar, billing, legal gate G7 |
| 8 | P8 | Evaluation, pilots, red-team, launch |

A 6-week compressed cut line (ship Passport only, PWA instead of Flutter, defer Lead Scout full and Radar) is defined in the plan.

**Later:** accounting integrations (QuickBooks, Xero) and payment links, team mode with shared memory and role-based access, hands-free voice assistant, Reputation API (only after Radar has data), white-label Passport.

## 17. Business model

All prices are hypotheses to test with real users.

| Plan | Price | Includes |
|---|---|---|
| Free | $0 | Limited promise tracking, basic Passport, 3 payer lookups/month |
| Pro | $9-15/mo | Unlimited tracking, Lead Scout, Cash Guardian, verified Passport, 20 lookups/month, apps |
| Business | $29-49/seat/mo | Shared team memory, branded Passport, unlimited lookups, API, priority support |

Other streams: setup service (months 1-3), lookup packs (month 3+), Reputation API (after data volume), partner referrals and white-label (later, with disclosure and consent).

**Go-to-market:** one niche in one country community first; Passport links as a viral loop; a 90-second demo sent to 20 prospects a week; weekly build-in-public posts.

Illustration (not a forecast): 200 Pro users at $12/month is about $2,400 MRR. Gross margin above 75 % depends on keeping model, speech and hosting cost per active user low, and store commissions reduce it further. Measure in Phase 8.

## 18. Honest notes: what is ordinary or risky

Summary of the audit in `IMPLEMENTATION_PLAN.md` Section 1.

**Ordinary / commodity (build lean, do not over-invest)**
- Meeting summaries and generic briefs (many notetakers exist). Keep only extraction and the invoice cross-link.
- Time Planner / energy-aware scheduling (auto-schedulers exist). Shipped as a deterministic "Lite" version; ML focus-pattern learning deferred.
- Promise extraction alone (several commitment trackers exist). Differentiation comes from Calibration and the Trust Layer.
- Lead Scout signal monitoring (crowded, legally risky). Lite mode first.
- Future items: per-user fine-tuning, negotiation coach, white-label, partner referrals (low defensibility or conflict of interest).

**Redundant or inconsistent in the original proposal**
- Two schedulers (Celery and APScheduler) - use Celery only.
- "Mobile app and offline-first" listed as future work although already in scope.
- "4 weeks" vs "6 weeks" MVP - plan uses 8 weeks with a 6-week cut line.
- Differentiator scheduled last while lower-value modules were "must-have" - reordered.
- Vague targets ("bands correct for most clients") - replaced with numeric ones.

**Real risks**
- Payer Radar cold start and legal exposure (defamation, data protection, credit-reporting rules).
- Gmail restricted-scope verification and security assessment.
- Platform policy changes (Google, Apple, WhatsApp/Meta).
- Evaluating on synthetic data is circular - not used for headline metrics.
- Small per-user data for the Forecaster - mitigated with shrinkage priors and honest "insufficient data" states.
- Novelty cannot be proven by search - validate with 10-15 user interviews.

## 19. Contributing

1. Read `IMPLEMENTATION_PLAN.md` and pick the next unchecked step.
2. Branch: `feat/P<phase>.<step>-short-name`.
3. Write tests first for deterministic modules; keep LLM outputs schema-validated.
4. Run `make lint test eval-smoke` before opening a PR.
5. Record decisions that deviate from the plan in `docs/adr/`.
6. Never add auto-send behaviour, never log secrets or raw client data, never merge a prompt change without a passing regression run.

## 20. Instructions for AI coding agents

If you are an AI coding agent (Antigravity, VS Code agent mode, Claude Code, Copilot, etc.):

1. Read this README, then **`IMPLEMENTATION_PLAN.md` in full** before writing code.
2. Execute steps in order; mark checkboxes as you finish them; respect every **GATE** (stop and ask the human).
3. Obey the hard product rules in Plan Section 0: approval before any outbound action, untrusted content is data, schema-validated LLM output, deterministic math in code, facts-only Radar.
4. Do not invent API signatures, library versions, prices or model IDs; check current documentation and pin versions.
5. Use the mock LLM for tests; keep real API calls out of CI except the explicitly marked evaluation jobs.
6. After each step run tests, update `CHANGELOG.md`, and commit with `feat(P<x>.<y>): ...`.
7. When something in the plan seems wrong or outdated, write an ADR and ask the human instead of silently deviating.

## 21. License and disclaimer

License: *to be chosen by the project owner* (placeholder - add `LICENSE`).

This software provides operational assistance, forecasts and reliability metrics. It is **not** legal, financial or credit advice. Forecasts are probabilistic and can be wrong. Payer Radar outputs are statistical summaries of consented timing data, not statements about any company's character or creditworthiness. Pricing, store fees, platform policies and competitor information in this repository are assumptions dated 2 Dec 2026 and must be re-verified before launch.
