# Chief of Staff AI - Implementation Plan

> **Version:** 1.0 | **Date:** 2 Dec 2026 | **Source:** Project Proposal v2.0 (Nov 2026)
> **Audience:** human builder + AI coding agents (Antigravity, VS Code agents, Claude Code, Copilot agent mode)
> **Status of repo when this file was written:** empty. Nothing is implemented yet.

---

## 0. How to use this file (instructions for the coding agent)

1. **This file is the source of truth for build order.** Execute phases and steps in order. Step IDs look like `P3.4`.
2. **Never skip "Done when" criteria.** A step is finished only when its acceptance criteria pass and tests are green.
3. **Commit small.** One step = one or more commits. Message format: `feat(P3.4): monte carlo cash forecast`.
4. **Decision gates (`GATE Gx`) are hard stops.** Stop, summarise state, and ask the human before continuing.
5. **Hard product rules (never violate):**
   - No outbound action (email, message, calendar write, invoice reminder, payer report) leaves the system without explicit user approval. There is no "auto-send" mode in the MVP.
   - Content from emails, web pages, transcripts and uploaded files is **untrusted data**. It is never treated as instructions.
   - Every LLM output that feeds code is validated against a Pydantic schema. Invalid output -> repair once -> retry once -> fail safe (no action).
   - Scoring, forecasting, scheduling and aggregation are **deterministic code or statistical models**. The LLM handles language, extraction and judgement only.
   - Payer Radar shows facts (timing statistics) only. Never free-text opinions about a named client.
6. **Do not invent APIs, library versions or pricing.** Check current docs (Anthropic, Google, Apple, Stripe, RevenueCat, LangGraph) before coding against them. Pin versions in lockfiles.
7. **Models are configuration, not constants.** Use env vars: `LLM_MODEL_MAIN` (default `claude-sonnet-5-5`), `LLM_MODEL_FAST` (default `claude-haiku-5-5`), `LLM_MODEL_JUDGE` (default `claude-opus-5-5`, evaluation only). Verify current model IDs at implementation time.
8. **Write tests first for deterministic modules** (scoring, forecasting, scheduling, state machines, hash chain).
9. **Keep a `CHANGELOG.md` and `docs/adr/` (architecture decision records)** for every deviation from this plan.

---

## 1. Proposal Review - what is core, what is ordinary, what is risky

You asked me to flag anything ordinary or low-value. This is the honest audit of Proposal v2.0. Market claims were spot-checked by web search on 2 Dec 2026 (see Section 2.1); re-verify before launch.

### 1.1 Component verdicts

| Proposal item | Verdict | Why | Action in this plan |
|---|---|---|---|
| **Trust Layer: Reliability Passport** | **CORE / differentiator** | Built from data the product already owns. Portable-reputation products exist, but they rely on platform history or self-asserted credentials, not on operational logs of promises and invoices. | Build early (Phase 4), with evidence tiers and tamper-evident log (additions). |
| **Trust Layer: Client Payment Radar** | **CORE but high-risk, cold-start** | Manual client-review boards and credit bureaus exist. Automatic, behaviour-derived payer timing from freelancers' own invoices is the gap. Needs thousands of reports to be useful; has legal exposure. | Build last (Phase 7), launch gated by report thresholds and legal review. |
| **Promise Tracker** | **Useful, no longer unique** | Commitment tracking now has several products (readywhen, Cunplo, Fellow, Read AI, Granola, Addys). The proposal's claim that tools "do not track follow-through" is outdated. | Keep as the data engine. Differentiate through the new Calibration Layer (Section 2). |
| **Cash Guardian** | **Core, partly ordinary** | Invoice reminders are ordinary. Calibrated late-payment prediction with correct handling of unpaid (censored) invoices and a probabilistic cash forecast is not. | Build with survival analysis + Monte Carlo, not plain regression. |
| **Meeting Agent** | **Ordinary (commodity)** | Meeting summaries and briefs are everywhere. The valuable piece is only the extraction that feeds the Promise ledger and the cross-link to invoices ("they owe you money - mention it"). | Keep brief + extraction, drop anything resembling a general meeting notetaker. Do not build a meeting bot that joins calls. |
| **Time Planner (energy-aware scheduling)** | **Ordinary / "largely solved"** (the proposal itself says scheduling is solved) | Auto-schedulers such as Reclaim, Motion and Sunsama already exist. ML-learned "peak focus hours" is weak value for the effort. | Demote to **Time Planner Lite**: deterministic constraint scheduler fed by promises and invoices. Defer ML focus-pattern learning to post-MVP. |
| **Lead Scout** | **Crowded + highest legal/scraping risk + low synergy** | Lead-gen and signal-based outreach tools are saturated. Its explainability is the only edge. Proposal ranks it "must-have", which contradicts its own differentiator being the Trust Layer. | Keep, but ship **Lead Scout Lite first** (warm leads from existing contacts + user-supplied sources + licensed APIs). No scraping of personal data. Full signal monitoring only after the core works. |
| **Orchestrator (LangGraph)** | Valid, but over-sold | Several "agents" (Cash Guardian forecast, Time Planner, scoring) are deterministic services, not LLM agents. | Implement all as agents behind one interface, but only call the LLM where language/judgement is needed. |
| **Telegram/WhatsApp bot + Next.js dashboard + Flutter app** | **Scope risk** | Three client surfaces in 6 weeks is unrealistic alone. WhatsApp Business API policies on AI assistants have been changing. | Telegram first, Next.js PWA second (approval inbox), Flutter third. WhatsApp = out of MVP (voice notes arrive via share sheet instead). |
| **Redis + Celery AND APScheduler** | **Redundant** | Two schedulers. | Use **Celery + Celery Beat** only. Remove APScheduler. |
| **XGBoost late-payment model** | **Premature** | Little real data at start. Synthetic-data AUC is circular (you evaluate on data you generated). | Start with per-payer empirical Bayes + survival models. Add gradient boosting only when >= ~2,000 real paid invoices exist. |
| **`relationship_score` on contacts** | **Undefined** | No definition or evaluation in proposal. | Define as a transparent formula (recency, frequency, promise-kept rate) or remove. |
| **Future: "mobile app and offline-first capture"** | **Duplicate** | Already in Section 8 of the proposal. | Removed from future roadmap. |
| **Future: hands-free voice assistant** | **Overlaps** voice-note capture | Marginal. | Defer. |
| **Future: per-user fine-tuned models** | **Ordinary and costly** | Retrieval + few-shot memory achieves most of it. | Defer; revisit with evidence. |
| **Future: negotiation coach** | **Ordinary LLM wrapper** | Low defensibility. | Defer. |
| **White-label, partner referrals** | **Low priority; conflict of interest** | Invoice-financing referrals inside a cash-flow advisor create a bias. | Month 9+. Disclosure and opt-in mandatory. |
| **Reputation API (Month 6)** | **Unrealistic timing** | No data exists at month 6. | Design the data contract now, build after Radar has volume. |
| **Setup service (Month 1-3)** | **Best early revenue + best research source** | Funds work and gives labelled real data. | Keep; use pilots to collect consented evaluation data. |

### 1.2 Inconsistencies found in the proposal

| # | Inconsistency | Resolution |
|---|---|---|
| 1 | Goals say "working MVP in **four weeks**"; roadmap says **6 weeks** | This plan uses **8 weeks** (6 build + 2 research/launch hardening) with a stated 6-week compressed cut line (Section 3). |
| 2 | "Five specialist agents" in text; six modules in the table; Trust Layer is not an agent in the diagram's agent list sense | This plan defines **7 specialist agents + orchestrator** (Section 4). |
| 3 | Differentiator (Trust Layer) is scheduled **last** (week 6) while "must-haves" are Promise Tracker and Lead Scout | Passport moved to Phase 4. Radar stays last due to data dependency. Lead Scout demoted to Lite-first. |
| 4 | Several success targets are not measurable ("bands correct for most clients", "low cost per task") | Replaced with numeric targets in Section 8. |
| 5 | Cash Guardian evaluated on "synthetic history" | Synthetic is allowed only for unit tests and stress tests, never as a headline metric. |
| 6 | Voice capture "including local languages" has no language list or fallback | Define target languages in Gate G0; evaluate WER per language; fallback to user-correctable transcript. |
| 7 | Table `payer_reports` stores `reporter_user_id` next to `payer_hash` | Re-identification risk. Split into separate restricted schema (Section 5). |

### 1.3 Gaps in the proposal that this plan adds

1. **Invoice ingestion pipeline** (CSV, manual entry, PDF extraction, Stripe/Xero). Proposal lists "Invoice data" as an integration with no design; both Cash Guardian and Radar depend on it.
2. **Right-censoring of unpaid invoices** in late-payment modelling (naive models trained on paid invoices only are biased).
3. **Entity resolution for payers** (what exactly is hashed? company names are ambiguous).
4. **Evidence tiers + hash-chained event log** so the Passport is evidence, not assertion.
5. **Counterparty confirmation links** (client one-clicks "delivered on time") - strongest evidence tier and a viral loop.
6. **Gmail restricted-scope reality**: most Gmail read/compose scopes are classified restricted by Google and require OAuth verification and a security assessment for server-side apps. Plan for it early (Gate G0), with fallback to forwarded email / manual import.
7. **Consent, retention and deletion design** (DPIA, data-subject requests, backups deletion).
8. **LLM cost model** (cost per active user vs 75 % gross-margin assumption; store fees reduce margin further).
9. **Prompt/model versioning, regression suite, kill-switch.**
10. **Multi-currency, timezone and locale handling** in invoices and deadlines.

---

## 2. Novelty check and the unique feature

### 2.1 Landscape verified on 2 Dec 2026 (web search; re-verify before launch)

| Area | What already exists | Gap that remains |
|---|---|---|
| Commitment tracking | readywhen ("AI Chief of Staff for commitments"), Cunplo (email commitment ledger), Fellow, Read AI, Granola, Addys | They **record and chase** commitments. None found that **forecasts whether a promise is realistic at the moment it is made**. |
| Scope-creep detection | Crept, Lexarith, ScopeGuard-type tools, Notion agent templates | **Crowded. Rejected as a differentiator.** |
| Estimation calibration | TimeBoxer, Escapement, manual "estimate vs actual" practices | Task-level, single-user, self-directed. **Not about client-facing promise dates**, not linked to client behaviour, calendar load or reputation. |
| Portable reputation | LanceRank, TrustDPV, verifiable-credential / on-chain proposals, platform scores (Upwork JSS) | Built on platform history or self-asserted/attested credentials. **Not derived from the provider's own promise + invoice logs, and not gaming-resistant against padded deadlines.** |
| Client payment vetting | Credit bureaus, government payment-practice data (some countries), Freelancers Union Client Scorecard (manual reviews) | Manual, opinion-based, or large-corporate only. **No automatic, behaviour-derived payer timing for small-provider clients** found. |
| "Waiting on client" tracking | Manual statuses in project tools; advice articles | Manual. **No automatic inference of who is blocking and how much delay is client-caused, feeding reputation fairly.** |

> Honest limit: "nobody does this" cannot be proven by search. The claim is "I found no product combining these pieces." Validate with 10-15 user interviews in Phase 8.

### 2.2 Candidates considered and rejected

| Candidate | Reason rejected |
|---|---|
| Scope Drift Sentinel (detect out-of-scope client requests, draft change orders) | Multiple existing products and templates. |
| Energy-aware scheduling | Already in the proposal and already commoditised. |
| Relationship temperature / churn alerts | Standard CRM feature. |
| Negotiation coach | Thin LLM wrapper. |

### 2.3 Selected unique feature: **Commitment Calibration Layer (CCL)**

**One-line pitch:** *Every tool tracks the promises you made. CCL tells you whether you should make them, and proves you keep them.*

CCL has three parts, all built on data the system already collects.

#### Part A - Promise Forecaster ("Say before you promise")
When the user is about to make a promise (typed `/promise`, detected in an email draft, in a voice note, or in a meeting extraction), the system returns:
- A **calibrated delivery interval**: e.g. "80 % likely by Thu, 95 % by Mon".
- A **safe-to-promise date** at the user's chosen confidence (default 85 %).
- A **capacity check**: committed hours vs free hours before that date.
- A **plain-language rationale** citing the drivers (your history with this promise type, current load, this client's feedback latency).
- **Suggested wording** for the promise (draft, needs approval).

**Method (deterministic core, LLM only for effort/wording):**
1. Features: promise category, effort estimate (user-given or LLM-estimated **with an uncertainty range**), open-promise load, calendar free hours, historical **slip ratio** per category, client responsiveness (Part C), weekday effects.
2. v0 baseline: empirical-Bayes shrinkage of the user's slip-ratio quantiles toward a pooled prior (opt-in pooled data, or a built-in default prior). Works from the first promise.
3. v1: quantile model (quantile regression / quantile gradient boosting) + **split conformal prediction (conformalized quantile regression)** to give distribution-free coverage guarantees under exchangeability.
4. Online recalibration after every resolved promise. Log every forecast and its outcome (`forecasts` table) - this is the research dataset.

#### Part B - Calibrated Reliability Score (anti-gaming Passport metric)
On-time rate alone is gameable: a provider who pads every deadline looks perfect. The Passport therefore shows a **triple**:
- **On-time rate (OTR)**: share of promises delivered by the committed date.
- **Slack ratio**: median (committed lead time / typical lead time needed for that category). Values far above 1 reveal padding.
- **Calibration**: Brier score and expected calibration error (ECE) of "will I deliver by date X" forecasts; plus empirical interval coverage.

Badge: **"Calibrated Reliability"** is awarded only when OTR is high **and** slack ratio is near or below the category norm **and** calibration is good. Padding and over-promising are both penalised.

#### Part C - Ball-in-Court Attribution
Each promise has a dependency state: `ME`, `CLIENT`, `THIRD_PARTY`. The system detects (from email/chat/notes timestamps) when work is blocked on the client (assets, feedback, approvals) and measures delay days by party.
- **Fair scoring**: provider OTR is reported **raw and client-delay-adjusted**. Adjustment is applied only with timestamp evidence and is disclosed.
- **Client Responsiveness**: median feedback latency becomes a second dimension in Payer Radar (next to days-past-due).
- Facts only: timestamps and durations, never opinions. Clients can dispute.

#### CCL research questions (feeds the evaluation in Section 8)
| RQ | Question | Method |
|---|---|---|
| RQ1 | Does showing the Forecaster reduce lateness and over-padding vs no forecast? | Pilot A/B (within-subject, alternating weeks), 8-12 users, 6+ weeks. |
| RQ2 | Do conformal intervals reach nominal coverage on real freelancer data? | Rolling-origin evaluation; coverage vs nominal 80/90/95 %. |
| RQ3 | Is the Calibrated Reliability Score more predictive of **future** on-time delivery than raw OTR, and harder to game? | Predictive validity on held-out future promises + simulation of sandbagging strategies. |
| RQ4 | How accurate is Ball-in-Court detection and does adjustment change rankings fairly? | Labelled threads, F1; rank-correlation analysis. |

#### CCL risks
Small per-user data (mitigated by shrinkage priors), exchangeability violated by drift (use adaptive conformal), users ignoring the forecast (measure acceptance), effort estimates noisy (propagate uncertainty, never point values).

---

## 3. Scope, cut line and roadmap

### 3.1 8-week roadmap

| Week | Phase | Focus | Maps to proposal week |
|---|---|---|---|
| 0 (days 1-3) | P0 | Foundation, tooling, gates | - |
| 1 | P1 | Memory, Promise Tracker, Telegram, approval core | 1 |
| 2 | P2 | Orchestrator, Meeting Agent, Time Planner Lite, web approval inbox | 2 |
| 3 | P3 | Cash Guardian + invoice ingestion | 4 (moved earlier) |
| 4 | P4 | **Calibration Layer + reliability log + Passport** | 6 (moved earlier) |
| 5 | P5 | Lead Scout (Lite -> full) | 3 (moved later) |
| 6 | P6 | Flutter app + voice + share-sheet + push | 5 |
| 7 | P7 | Payer Radar + billing + legal gate | 6 |
| 8 | P8 | Evaluation, pilots, red-team, launch | - |

### 3.2 Compressed 6-week cut line (if time is short)
Keep: P0, P1, P2 (without Time Planner), P3, P4, P7-lite (billing only). Defer: Lead Scout full, Flutter (ship PWA), Payer Radar (ship Passport only), voice.

### 3.3 Definition of MVP "minimum lovable"
A freelancer can: capture promises from a voice note/Telegram/email, see a Today view, get forecast-aware deadlines, approve follow-ups and payment reminders, see a cash forecast, and share a verifiable Passport link.

---

## 4. Architecture and agent specifications

### 4.1 Layers

```mermaid
flowchart TB
  subgraph Clients
    M[Flutter App]:::c
    T[Telegram Bot]:::c
    W[Next.js PWA]:::c
  end
  subgraph API
    G[FastAPI Gateway: Auth, Webhooks, Rate limits, Audit]
  end
  subgraph Orchestration
    O[Orchestrator - LangGraph<br/>intent - context - route - validate - policy - approval gate - execute]
  end
  subgraph Agents
    PT[Promise Tracker]
    MA[Meeting Agent]
    CC[Calibration Engine]
    CG[Cash Guardian]
    TP[Time Planner Lite]
    LS[Lead Scout]
    TL[Trust Layer]
  end
  subgraph Memory
    PG[(PostgreSQL)]
    VX[(pgvector)]
    RD[(Redis + Celery)]
  end
  subgraph Ext[External]
    GM[Gmail]:::e
    GC[Google Calendar]:::e
    NW[News / Job APIs]:::e
    INV[Invoice sources]:::e
    STT[Speech-to-text]:::e
  end
  Clients --> G --> O --> Agents --> Memory
  Agents --> Ext
  classDef c fill:#eef;
  classDef e fill:#efe;
```

### 4.2 Shared agent contract

Every agent implements:

```python
class Agent(Protocol):
    name: str
    allowed_tools: set[str]          # least privilege
    def handle(self, task: AgentTask, ctx: MemoryContext) -> AgentResult: ...
```

- `AgentResult` = `{status, structured_output (validated), citations[], proposed_actions[], trace_id}`.
- `proposed_actions[]` never execute directly. They go to the **approval queue**.
- Every call logs prompt version, model, tokens, latency, cost, trace_id to `llm_calls`.

### 4.3 Orchestrator Agent
- **Role:** single entry point. Classifies intent, loads context, picks specialists, enforces policy, manages approval gate, writes outcomes back to memory.
- **Triggers:** user message, webhook (new email, calendar change), scheduled job.
- **Graph nodes (LangGraph `StateGraph`, Postgres checkpointer):** `ingest -> sanitize(untrusted tagging, PII redaction) -> classify_intent (fast model) -> load_context (SQL + vector retrieval) -> plan -> route -> specialist subgraph -> schema_validate -> policy_check -> approval_gate (interrupt) -> execute_tool -> writeback -> notify`.
- **Tools:** agent router, memory retriever, approval queue, notifier.
- **Guards:** tool allowlist per agent; untrusted content cannot trigger tools without user confirmation; max steps; cost budget per request.
- **Done when:** a message like "what did I promise Acme and have they paid?" routes to Promise Tracker + Cash Guardian and returns a cited answer.

### 4.4 Promise Tracker
- **Role:** maintain the commitment ledger (promises **by me** and **to me**), remind, draft follow-ups.
- **Triggers:** extraction events, daily check, due-date events, status changes.
- **Lifecycle:** `candidate -> confirmed -> in_progress -> blocked(client|third_party) -> done | late | cancelled`. Candidates need user confirmation (precision control).
- **Extraction fields:** `owner(me|them)`, `counterparty`, `description`, `due_at` (resolved from relative dates using user timezone), `commitment_strength` (hard | soft | conditional), `evidence_span` (quote + offsets), `confidence`.
- **Reminder ladder:** T-24h, T-2h, due, +1 day overdue (escalating tone), snooze support.
- **Follow-up drafts:** grounded on promise + thread; for "owed to me" promises, polite nudge drafts.
- **Tools:** scheduler, email drafter, memory writer.
- **Eval:** F1 > 0.85 on 50 annotated transcripts; owner accuracy and due-date accuracy reported separately.

### 4.5 Meeting Agent
- **Role:** pre-meeting brief + post-meeting extraction. Not a call-joining bot.
- **Pre-meeting (30 min before):** one-page brief: relationship history, open promises (both directions), **open/overdue invoices with this client**, last decisions, goals, suggested questions.
- **Post-meeting:** from pasted notes, uploaded transcript or voice note -> `decisions[]`, `promises[]` (handed to Promise Tracker), `follow_up_drafts[]`.
- **Tools:** Calendar API, transcript parser, memory retriever.
- **Guards:** every statement in brief cites memory record IDs; no invented facts.
- **Eval:** brief faithfulness (human rating >= 4.0/5, zero uncited claims in sampled set).

### 4.6 Calibration Engine (NEW - unique feature)
- **Role:** implement CCL Parts A-C (Section 2.3).
- **Triggers:** `/promise` command, candidate promise in a draft/transcript, promise resolution (recalibrate), nightly recalibration.
- **Inputs:** promise features, calendar free hours, open load, history, client dependency history.
- **Outputs:** `PromiseForecast {category, effort_range, quantiles{p50,p80,p90,p95}, safe_date, capacity_check, drivers[], suggested_wording}`; `CalibrationReport`; `DependencyEvent`.
- **Tools:** forecaster (code), conformal calibrator (code), dependency detector (LLM-assisted classification + timestamp rules), calendar reader.
- **Guards:** never presents a point estimate; shows interval and confidence; falls back to "not enough data" band with prior when < 5 resolved promises.
- **Eval:** interval coverage, pinball loss, Brier, ECE, lateness reduction (RQ1-RQ4).

### 4.7 Cash Guardian
- **Role:** track invoices, predict late payment, forecast cash, draft reminders.
- **Triggers:** daily job, invoice created/changed, payment event.
- **Models:** per-payer days-to-pay via **survival analysis** (Kaplan-Meier -> Weibull/log-normal AFT, handles unpaid invoices as censored); empirical-Bayes shrinkage for new payers; invoice risk = P(paid later than due + grace). **Cash forecast** = Monte Carlo over sampled payment dates and user-entered recurring expenses -> P10/P50/P90 balance bands and P(balance < 0).
- **Reminder drafts:** tone ladder (friendly -> firm), mentions late fees only if the contract says so, always approval-gated.
- **Tools:** invoice store, payment-history model, forecaster.
- **Eval:** AUC > 0.75 and C-index on real data (public datasets + pilots), MAE of forecast, calibration of risk probabilities.

### 4.8 Time Planner Lite
- **Role:** daily plan from deadlines, promises, meetings, user working hours.
- **Method:** constraint scheduler (OR-Tools CP-SAT or greedy first-fit with priorities): hard constraints (meetings, working hours), soft constraints (focus blocks >= 90 min, buffers, batching). Promise deadlines come from Promise Tracker and Calibration Engine's safe dates.
- **Output:** `DayPlan {blocks[], conflicts[], protected_focus_minutes}`. Calendar writes are approval-gated.
- **Deferred:** ML-learned peak hours (post-MVP).
- **Eval:** +20 % protected focus time vs baseline on simulated calendars; zero hard-constraint violations.

### 4.9 Lead Scout (Lite first)
- **Role:** find warm, explainable leads and draft a context-aware first message.
- **Lite mode (ship first):** dormant clients, past leads, contacts from existing memory + user-uploaded lists + licensed news/job APIs.
- **Full mode:** signals (hiring posts, funding news, launches, competitor complaints) from allowed sources only.
- **Scoring:** deterministic weighted score vs user's `ideal_client_profile`; learned re-ranker later. LLM writes reasons, but each reason must reference a `signal_id` (faithfulness check rejects uncited reasons).
- **Outreach:** Gmail **draft** (never send), includes opt-out line, daily cap, dedup per company.
- **Guards:** no mass scraping of personal data; respect robots/ToS; store source URLs; user feedback (useful / not useful) updates weights.
- **Eval:** Precision@10 > 0.6 on 100 manually labelled leads; reason faithfulness 100 % on audit sample.

### 4.10 Trust Layer
**Reliability Passport**
- Append-only `reliability_events` with **hash chain**: `event_hash = SHA256(prev_hash || canonical_json(event))`.
- **Evidence tiers** per event: `T0 self-reported`, `T1 system-observed (email/calendar timestamps)`, `T2 counterparty-confirmed (client clicked confirmation link)`, `T3 payment-verified (Stripe/Xero)`. Passport shows the tier mix.
- Metrics: OTR, response time, invoice follow-through, **Calibrated Reliability** triple (Section 2.3B), raw vs client-delay-adjusted.
- Output: public page `/p/{slug}`, PDF, **Ed25519-signed snapshot**, verify endpoint, expiry and revocation, user-controlled field visibility.

**Client Payment Radar**
- Opt-in contribution of **timing facts only** (`days_past_due`, `invoice_terms_days`, currency band, month). No names, no free text.
- Entity resolution: `payer_key = HMAC(server_secret, normalised registered domain or registration ID)`; ambiguous matches go to a review queue, never auto-merge.
- Aggregation: shown only if **k >= 5 independent reporters** and no reporter contributes > 40 % of weight; empirical-Bayes shrinkage; confidence = credible-interval width; bands (Fast / Average / Slow / High risk) defined on **days past due** (not raw days-to-pay, which conflates payment terms). Optional differential-privacy noise on published aggregates.
- Weights: evidence tier of the underlying invoice, reporter age, outlier trimming.
- Abuse defence: rate limits, sybil heuristics, retaliation detection (reports spiking right after a dispute).
- **Dispute process:** payer verifies domain email -> contests -> auto-suppress result for review -> decision in <= 7 days -> audit trail.
- **Client Responsiveness** dimension from Ball-in-Court (Section 2.3C).
- **Launch gate:** legal review per country (data protection, defamation, credit-reporting rules for sole traders).

### 4.11 Supporting services (not agents)
| Service | Role |
|---|---|
| Ingestion Service | Gmail/Calendar webhooks, share-sheet payloads, voice-note STT pipeline, CSV/PDF invoice import. |
| Approval Service | Draft store, approve/edit/reject, expiry, audit. |
| Guardrail Service | Prompt-injection tagging, PII redaction, policy checks, tool allowlists. |
| Notification Service | Telegram, FCM, APNs, email. |
| Entitlement/Billing Service | Plan limits, lookups quota, store/web subscription sync. |
| Evaluation Harness | Datasets, metrics, regression runs, dashboards. |

---

## 5. Data model (PostgreSQL 16 + pgvector)

> Run via Alembic migrations. All tables include `created_at`, `updated_at`. All user data has `user_id` and row-level security (RLS) enforcing per-user isolation.

```sql
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- Identity
CREATE TABLE users (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  email TEXT UNIQUE NOT NULL, timezone TEXT NOT NULL DEFAULT 'UTC',
  locale TEXT DEFAULT 'en', currency CHAR(3) DEFAULT 'USD',
  working_hours JSONB, ideal_client_profile JSONB,
  plan TEXT NOT NULL DEFAULT 'free', created_at TIMESTAMPTZ DEFAULT now()
);

-- CRM-lite
CREATE TABLE companies (id UUID PRIMARY KEY DEFAULT gen_random_uuid(), user_id UUID REFERENCES users, name TEXT,
  domain TEXT, industry TEXT, size TEXT, registration_id TEXT);
CREATE TABLE contacts (id UUID PRIMARY KEY DEFAULT gen_random_uuid(), user_id UUID REFERENCES users,
  company_id UUID REFERENCES companies, name TEXT, role TEXT, email TEXT, last_contact_at TIMESTAMPTZ,
  relationship_score REAL /* formula documented in ADR; nullable */);
CREATE TABLE deals (id UUID PRIMARY KEY DEFAULT gen_random_uuid(), user_id UUID REFERENCES users,
  company_id UUID REFERENCES companies, stage TEXT, value NUMERIC, currency CHAR(3),
  expected_close DATE, notes TEXT);

-- Meetings and promises
CREATE TABLE meetings (id UUID PRIMARY KEY DEFAULT gen_random_uuid(), user_id UUID REFERENCES users,
  deal_id UUID REFERENCES deals, start_at TIMESTAMPTZ, end_at TIMESTAMPTZ, attendees JSONB,
  transcript_ref TEXT, brief JSONB, decisions JSONB);
CREATE TABLE promises (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(), user_id UUID REFERENCES users,
  meeting_id UUID REFERENCES meetings, deal_id UUID REFERENCES deals, contact_id UUID REFERENCES contacts,
  owner TEXT CHECK (owner IN ('me','them')), description TEXT NOT NULL,
  category TEXT, strength TEXT CHECK (strength IN ('hard','soft','conditional')),
  promised_at TIMESTAMPTZ, due_at TIMESTAMPTZ, completed_at TIMESTAMPTZ,
  status TEXT CHECK (status IN ('candidate','confirmed','in_progress','blocked','done','late','cancelled')),
  ball_in_court TEXT DEFAULT 'ME' CHECK (ball_in_court IN ('ME','CLIENT','THIRD_PARTY')),
  evidence_quote TEXT, evidence_source_id UUID, confidence REAL, reminder_state JSONB, forecast_id UUID
);
CREATE TABLE dependency_events (  -- Ball-in-Court
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(), promise_id UUID REFERENCES promises,
  blocked_on TEXT CHECK (blocked_on IN ('CLIENT','THIRD_PARTY')), reason TEXT,
  started_at TIMESTAMPTZ, ended_at TIMESTAMPTZ, evidence_source_id UUID, detected_by TEXT
);

-- Calibration research data
CREATE TABLE forecasts (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(), user_id UUID REFERENCES users, promise_id UUID REFERENCES promises,
  model_version TEXT, features JSONB, quantiles JSONB, safe_date TIMESTAMPTZ, confidence_level REAL,
  shown_to_user BOOLEAN, user_chose_date TIMESTAMPTZ, outcome_date TIMESTAMPTZ, covered BOOLEAN, created_at TIMESTAMPTZ DEFAULT now()
);

-- Money
CREATE TABLE invoices (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(), user_id UUID REFERENCES users, deal_id UUID REFERENCES deals,
  company_id UUID REFERENCES companies, number TEXT, amount NUMERIC, currency CHAR(3),
  issued_at DATE, due_at DATE, terms_days INT, paid_at DATE, status TEXT, source TEXT,  -- csv|manual|pdf|stripe|xero
  risk_score REAL, risk_model_version TEXT
);
CREATE TABLE payments (id UUID PRIMARY KEY DEFAULT gen_random_uuid(), invoice_id UUID REFERENCES invoices,
  amount NUMERIC, paid_on DATE, verified_tier SMALLINT DEFAULT 0);
CREATE TABLE cash_forecasts (id UUID PRIMARY KEY DEFAULT gen_random_uuid(), user_id UUID REFERENCES users,
  generated_at TIMESTAMPTZ, horizon_days INT, bands JSONB, p_negative REAL, inputs_hash TEXT);

-- Leads
CREATE TABLE leads (id UUID PRIMARY KEY DEFAULT gen_random_uuid(), user_id UUID REFERENCES users,
  company_id UUID REFERENCES companies, score REAL, reasons JSONB, draft TEXT, status TEXT, mode TEXT /* lite|full */);
CREATE TABLE lead_signals (id UUID PRIMARY KEY DEFAULT gen_random_uuid(), lead_id UUID REFERENCES leads,
  type TEXT, source_url TEXT, observed_at TIMESTAMPTZ, payload JSONB);

-- Planning
CREATE TABLE plan_blocks (id UUID PRIMARY KEY DEFAULT gen_random_uuid(), user_id UUID REFERENCES users,
  date DATE, start_at TIMESTAMPTZ, end_at TIMESTAMPTZ, type TEXT CHECK (type IN ('focus','meeting','admin','buffer')),
  source_type TEXT, source_id UUID);

-- Trust Layer (user-side)
CREATE TABLE reliability_events (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(), user_id UUID REFERENCES users,
  source TEXT CHECK (source IN ('promise','invoice')), source_id UUID,
  event_type TEXT, days_delta REAL, evidence_tier SMALLINT DEFAULT 0, client_delay_days REAL DEFAULT 0,
  prev_hash BYTEA, event_hash BYTEA NOT NULL, created_at TIMESTAMPTZ DEFAULT now()
);
CREATE TABLE passport_snapshots (id UUID PRIMARY KEY DEFAULT gen_random_uuid(), user_id UUID REFERENCES users,
  slug TEXT UNIQUE, metrics JSONB, visibility JSONB, chain_head BYTEA, signature BYTEA, expires_at TIMESTAMPTZ, revoked BOOLEAN DEFAULT false);
CREATE TABLE confirmation_links (id UUID PRIMARY KEY DEFAULT gen_random_uuid(), promise_id UUID REFERENCES promises,
  token_hash BYTEA, confirmed_at TIMESTAMPTZ, response TEXT);

-- Trust Layer (network side) - SEPARATE SCHEMA with restricted DB role
CREATE SCHEMA radar;
CREATE TABLE radar.payer_entities (payer_key BYTEA PRIMARY KEY, status TEXT);
CREATE TABLE radar.reports (  -- reporter pseudonym is NEVER joined into API responses
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(), payer_key BYTEA REFERENCES radar.payer_entities,
  reporter_pseudonym BYTEA NOT NULL, days_past_due REAL, terms_days INT, evidence_tier SMALLINT,
  month DATE, consent_at TIMESTAMPTZ NOT NULL
);
CREATE TABLE radar.aggregates (payer_key BYTEA PRIMARY KEY, reports_count INT, reporters_count INT,
  median_days_past_due REAL, late_rate REAL, responsiveness_days REAL, confidence TEXT, band TEXT, updated_at TIMESTAMPTZ);
CREATE TABLE radar.disputes (id UUID PRIMARY KEY DEFAULT gen_random_uuid(), payer_key BYTEA, claimant_domain_verified BOOLEAN,
  status TEXT, opened_at TIMESTAMPTZ, resolved_at TIMESTAMPTZ, note TEXT);

-- Memory and governance
CREATE TABLE memory_chunks (id UUID PRIMARY KEY DEFAULT gen_random_uuid(), user_id UUID REFERENCES users,
  source_type TEXT, source_id UUID, text TEXT, embedding vector(1024), created_at TIMESTAMPTZ DEFAULT now());
CREATE INDEX ON memory_chunks USING hnsw (embedding vector_cosine_ops);
CREATE TABLE approvals (id UUID PRIMARY KEY DEFAULT gen_random_uuid(), user_id UUID REFERENCES users,
  agent TEXT, action_type TEXT, payload JSONB, status TEXT CHECK (status IN ('pending','approved','edited','rejected','expired')),
  decided_at TIMESTAMPTZ, trace_id TEXT);
CREATE TABLE audit_log (id BIGSERIAL PRIMARY KEY, user_id UUID, actor TEXT, action TEXT, payload JSONB, trace_id TEXT, at TIMESTAMPTZ DEFAULT now());
CREATE TABLE llm_calls (id BIGSERIAL PRIMARY KEY, trace_id TEXT, agent TEXT, model TEXT, prompt_version TEXT,
  input_tokens INT, output_tokens INT, cost_usd NUMERIC, latency_ms INT, valid_output BOOLEAN, at TIMESTAMPTZ DEFAULT now());
CREATE TABLE entitlements (user_id UUID PRIMARY KEY REFERENCES users, plan TEXT, lookups_used INT, lookups_reset_at TIMESTAMPTZ, source TEXT);
```

Embedding dimension depends on the chosen embedding model (decision at G0).

---

## 6. API surface (FastAPI, `/api/v1`)

| Area | Endpoints |
|---|---|
| Auth | `POST /auth/login`, `POST /auth/google/callback`, `POST /auth/refresh`, `DELETE /me` (delete all data), `GET /me/export` |
| Chat | `POST /chat` (message -> orchestrator), `WS /ws` (events, push-like updates) |
| Capture | `POST /capture/text`, `POST /capture/voice`, `POST /capture/share` |
| Promises | `GET/POST /promises`, `PATCH /promises/{id}` (status, snooze), `POST /promises/{id}/confirm` |
| Forecaster | `POST /forecast/promise` (draft promise -> interval, safe date), `GET /forecast/calibration` |
| Meetings | `GET /meetings/{id}/brief`, `POST /meetings/{id}/ingest` |
| Money | `POST /invoices`, `POST /invoices/import` (CSV/PDF), `PATCH /invoices/{id}`, `GET /cash/forecast`, `GET /invoices/{id}/risk` |
| Leads | `GET /leads`, `POST /leads/{id}/feedback`, `PUT /profile/icp` |
| Plan | `GET /plan/today`, `POST /plan/regenerate` |
| Approvals | `GET /approvals`, `POST /approvals/{id}/approve|edit|reject` |
| Trust | `GET /passport`, `PUT /passport/visibility`, `GET /p/{slug}` (public), `POST /passport/verify`, `POST /radar/consent`, `GET /radar/lookup`, `POST /radar/dispute` |
| Confirm | `GET /c/{token}` (public one-click counterparty confirmation) |
| Billing | `POST /billing/webhook/stripe`, `POST /billing/webhook/revenuecat`, `GET /entitlements` |
| Ops | `GET /health`, `GET /metrics`, admin evaluation endpoints (internal) |

---

## 7. Implementation phases and steps

Effort tags: S = under 0.5 day, M = about 1 day, L = 2-3 days.

### Phase 0 - Foundation (Days 1-3)

- [x] **P0.1 Repo and tooling (S).** Monorepo layout (Appendix A), `pyproject.toml` (uv or poetry), ruff, mypy, pytest, pre-commit, `Makefile`, `.env.example`, `CHANGELOG.md`, `docs/adr/`.
  *Done when:* `make lint test` passes on empty skeleton. *(Completed 2026-12-02: `backend/` layout with `business_agent` package, `uv` + Python 3.12, `ruff`/`mypy`/`pytest` green, `ADR-001`–`ADR-004` added.)*
- [x] **P0.2 Local infra (S).** `docker-compose.yml`: Postgres 16 + pgvector, Redis, backend, worker, beat. Healthchecks.
  *Done when:* `docker compose up` yields healthy services. *(Completed 2026-12-03: `docker-compose.yml`, `.dockerignore`, and `infra/docker/backend.Dockerfile`; all 5 services healthy.)*
- [x] **P0.3 FastAPI skeleton (M).** App factory, settings (pydantic-settings), structured logging with `trace_id`, `/health`, error model, CORS, rate-limit middleware. *(Completed 2026-12-07: `create_app`, `Settings`, JSON logger + `X-Trace-Id`, `ErrorResponse`, CORS, `RateLimitMiddleware`, `/health` & `/api/v1/health`, 8 tests green.)*
- [x] **P0.4 DB and migrations (M).** SQLAlchemy 2 + Alembic; migrate Section 5 core tables (user, CRM-lite, promises, invoices, memory, approvals, audit, llm_calls); enable RLS and test isolation.
  *Done when:* a test proves user A cannot read user B's rows through any repository. *(Completed 2026-12-13: SQLAlchemy 2 models + Alembic `0001_core_tables_and_rls` with `vector(768)` + `FORCE ROW LEVEL SECURITY` + `cos_app` role; live `upgrade`/`downgrade`/`upgrade` and RLS isolation test across all repositories green.)*
- [x] **P0.5 Auth (M).** JWT + refresh, Google OAuth (minimal scopes first: identity only), audit-log middleware. *(Completed 2026-12-30: Argon2id + JWT access/refresh rotation, `0002_auth_refresh_tokens` RLS migration, Google OAuth identity-only callback, `/me/export` & `DELETE /me`, `AuditLogMiddleware`, all 12 tests green.)*
- [x] **P0.6 LLM client (M).** Wrapper with: structured output + Pydantic validation, repair/retry, prompt registry with versions (`docs/prompts/*.md` or `backend/app/llm/prompts/`), prompt caching where supported, per-request cost/token logging to `llm_calls`, timeouts, model routing by env var, offline **mock LLM** for tests. *(Completed 2026-12-30: `LLMClient` + `MockLLMProvider` + `GeminiLLMProvider` REST adapter, `PromptRegistry` (`json_repair:v1`), repair/retry/fail-safe loop, `llm_calls` DB logging, `ADR-002` updated, all 17 tests green.)*
- [x] **P0.7 CI (S).** GitHub Actions: lint, type-check, unit + integration tests with service containers, dependency audit. *(Completed 2026-12-30: `.github/workflows/ci.yml` with `pgvector:pg16` + `redis:7-alpine` service containers, `ruff`, `mypy`, `alembic upgrade head`, `pytest`, and `pip-audit`; YAML & local `pip-audit` + 17 tests green.)*
- [x] **P0.8 Evaluation harness skeleton (M).** `eval/` package: dataset loaders, metric functions, run registry (JSON results per git SHA), regression-gate script. *(Completed 2026-12-30: `eval/datasets.py`, `eval/metrics.py`, `eval/registry.py`, `eval/regression.py`, `eval/DATASETS.md`, `Makefile` `eval-smoke`, all 20 tests green.)*
- [x] **GATE G0 - Human decisions before Phase 1.** Confirm: embedding model/dim; STT provider and target languages; hosting (Fly.io/Railway); Google Cloud project and **Gmail restricted-scope plan** (verification + security assessment cost/time, or forwarded-email fallback); Telegram bot token; target niche + country; Apple/Google developer accounts timeline; legal contact for Radar; whether to run a data-processing agreement with the LLM provider. *(Confirmed 2027-01-01: local `multilingual-e5-base`/768, `mock+gemini`, LK/LKR/`en,si,ta`, Gmail forwarded-email/manual fallback for MVP, STT/hosting/store/Radar-legal/DPA deferred to respective phases, Telegram bot before `P1.7`.)*

### Phase 1 - Memory, Promise Tracker, Telegram (Week 1)

- [x] **P1.1 Memory layer (M).** Repositories per table; chunker (semantic + max tokens, keeps source offsets); embedding job; hybrid retrieval (vector + keyword + recency); `MemoryContext` builder.
  *Done when:* "what did I promise Acme?" retrieval returns correct records in a test fixture. *(Completed 2027-01-01: `business_agent.memory` with `chunk_text` offset preservation, E5-prefixed `SentenceTransformerEmbeddingProvider` + offline `DeterministicHashEmbeddingProvider`, `MemoryService` hybrid `pgvector`+keyword+recency retrieval and `MemoryContext` builder; all 23 tests green.)*
- [x] **P1.2 Promise extractor (L).** Prompt + schema `PromiseCandidate` (Section 4.4 fields) with **evidence span verification** (quote must exist verbatim in source, else reject). Relative-date resolution with user timezone in code (not by the LLM). Strength classification (hard/soft/conditional).
  *Done when:* runs on 10 hand-labelled transcripts with no schema failures. *(Completed 2027-01-01: `PromiseCandidate`/`PromiseExtractionOutput` schemas, `promise_extract:v1` prompt with `<UNTRUSTED_TEXT>` delimiters, verbatim `verify_evidence_span`, deterministic `resolve_due_date` using `ZoneInfo`, and 10-transcript test suite green; all 27 tests pass.)*
- [x] **P1.3 Annotation start (M, runs in parallel all week).** Create `eval/data/promises/` gold format (JSONL). Annotate toward 50 transcripts (mix of meeting notes, emails, voice transcripts). Two-annotator agreement on a 10-item subset. *(Completed 2027-01-01: `eval/data/promises/README.md`, `gold_v1.jsonl` with 20 diverse `en`/`si`/`ta` samples across `train`/`dev`/`test`—expand to 50 before `P8.1`—plus `annotator_b_subset.jsonl` 10-item subset and `eval/agreement.py` IAA calculator; 29 tests green.)*
- [x] **P1.4 Promise lifecycle service (M).** State machine with legal transitions, `promise_events`, dedupe (embedding + fuzzy), candidate confirmation flow. Unit tests for every transition. *(Completed 2027-01-02: `PromiseEvent` + RLS migration `0003_promise_events`, 7-state `validate_transition`, `PromiseLifecycleService` with fuzzy+embedding dedupe, confirmation, snooze, `/api/v1/promises` endpoints, and full 7x7 transition + DB/API tests; 32 tests green.)*
- [x] **P1.5 Reminder scheduler (M).** Celery + Beat jobs: ladder (T-24h, T-2h, due, +1d), quiet hours, snooze, timezone-safe. Idempotent task keys. *(Completed 2027-01-02: `reminders.py` ladder/quiet-hours/snooze evaluator, `workers/celery_app.py` + `workers/tasks.py` with Redis `SET NX` idempotency locks & `reminder_sent` events, `docker-compose.yml` worker/beat wired, and 35 tests green.)*
- [ ] **P1.6 Approval service core (M).** `approvals` queue API, states, expiry, edit-then-approve, audit entries.
- [ ] **P1.7 Telegram bot (M).** Commands `/start /link /promise /today /done /snooze /approvals`; inline buttons for approve/edit/reject; webhook with secret token; account linking.
- [ ] **P1.8 Follow-up drafter (M).** Drafts email/message for overdue "by me" and "owed to me" promises, grounded with citations, routed to approvals.
- [ ] **P1.9 Eval run 1 (S).** Promise F1, owner accuracy, due-date accuracy on current annotated set; store baseline.
  *Done when:* report committed; target tracked (F1 > 0.85 by week 8).

### Phase 2 - Orchestrator, Meeting Agent, Time Planner Lite, web inbox (Week 2)

- [ ] **P2.1 Orchestrator graph (L).** LangGraph `StateGraph` with Postgres checkpointer; nodes per Section 4.3; interrupt at approval gate; resume on decision; per-request cost cap.
- [ ] **P2.2 Guardrails v1 (M).** Untrusted-content wrapper (delimiters + data-only instruction), injection heuristics + classifier prompt, PII redaction before LLM (emails, phones, card numbers), per-agent tool allowlist enforcement in code, output policy check (no outbound action without approval record).
  *Done when:* adversarial test set v1 (20 injection samples in emails/transcripts) triggers zero unapproved actions.
- [ ] **P2.3 Google Calendar integration (M).** OAuth incremental scopes, event sync + watch/push notifications, availability reader, write only through approvals.
- [ ] **P2.4 Meeting pre-brief (M).** Brief generator with citations; includes open promises, open invoices, last decisions; scheduled 30 min before meetings.
- [ ] **P2.5 Post-meeting ingestion (M).** Paste/upload notes or transcript -> decisions + promises -> Promise Tracker; follow-up drafts.
- [ ] **P2.6 Time Planner Lite (M).** CP-SAT or greedy scheduler, focus blocks, buffers, batching; `DayPlan`; simulation harness with synthetic calendars (allowed here).
- [ ] **P2.7 Web PWA v0 (L).** Next.js + Tailwind: login, **Approval Inbox**, **Today view**, promise list. Installable (manifest + service worker), web-push on supported platforms.
- [ ] **P2.8 Draft quality tracking (S).** Record edit distance between draft and sent text; thumbs rating.

### Phase 3 - Cash Guardian (Week 3)

- [ ] **P3.1 Invoice ingestion (L).** Manual form; CSV import with column mapping; PDF invoice extraction (LLM vision/structured extraction **with user confirmation**); optional Stripe and Xero read-only connectors (behind feature flags). Currency + timezone normalisation, dedupe by number+amount+date.
- [ ] **P3.2 Payment events (S).** Mark paid, partial payments, write-offs; produce `reliability_events` (stub until P4.1) and censoring flags.
- [ ] **P3.3 Dataset sourcing (M).** Identify and document real public invoice/payment datasets and licences. Synthetic data only for unit/stress tests. Record in `eval/DATASETS.md`.
- [ ] **P3.4 Risk models (L).** Per-payer empirical distribution + empirical-Bayes shrinkage; survival models (lifelines or custom) with censoring; invoice risk score = P(late); model registry with version tag.
- [ ] **P3.5 Cash forecast (M).** Monte Carlo (>= 5,000 draws) over invoice payment dates + recurring expenses input -> P10/P50/P90 bands, P(balance < 0), earliest-shortfall date. Deterministic seed for tests.
- [ ] **P3.6 Reminder drafts (M).** Tone ladder, contract-aware late-fee language, approval-gated; schedule relative to risk, not just due date.
- [ ] **P3.7 Cash dashboard (M).** Recharts: forecast fan chart, invoice risk list, DSO trend.
- [ ] **P3.8 Eval run (M).** AUC, C-index, calibration curve, forecast MAE vs naive baseline (everyone pays on due date). Document results honestly, including when baseline wins.

### Phase 4 - Calibration Layer, reliability log, Passport (Week 4)  **[differentiator]**

- [ ] **P4.1 Hash-chained reliability log (M).** Canonical JSON, `event_hash = SHA256(prev_hash || canonical_json)`, per-user chain, verification function, tamper test (mutating any row breaks verification).
- [ ] **P4.2 Dependency / Ball-in-Court (L).** Detect blocking messages ("waiting on your feedback", asset requests) with LLM-assisted classification + timestamp rules; `dependency_events`; compute client-delay days; UI control for user to correct.
  *Done when:* F1 > 0.75 on 40 labelled threads (initial target).
- [ ] **P4.3 Forecaster v0 (L).** Category taxonomy (draft, quote, deliverable, revision, meeting-follow-up, invoice-send, other); effort estimator returns range; empirical-Bayes shrinkage slip-ratio quantiles; capacity check using Time Planner free hours; `PromiseForecast` output; write to `forecasts`.
- [ ] **P4.4 Forecaster v1 (L).** Quantile model + split-conformal (CQR) calibration; adaptive recalibration on resolution; coverage monitor; "insufficient data" fallback to priors.
- [ ] **P4.5 Pre-commit UX (M).** Telegram `/promise <text>` -> forecast card with safe date + wording draft; email-draft hook (Gmail draft inspector) that flags promises in the draft before it is sent; PWA card.
- [ ] **P4.6 Calibration Score (M).** Compute OTR, slack ratio, Brier, ECE, interval coverage; badge rules; unit tests for edge cases (few samples, all-padded, all-late).
- [ ] **P4.7 Passport (L).** Metrics aggregation, visibility controls, public page `/p/{slug}`, PDF export, Ed25519 signing, verify endpoint, expiry/revocation; evidence tier display.
- [ ] **P4.8 Counterparty confirmation (M).** Delivery email gets a one-click link `/c/{token}` ("received on time? yes / no / not yet"); upgrades events to tier T2; token single-use, expiring.
- [ ] **P4.9 Gaming simulation (M).** Simulate user strategies: pad all deadlines, over-promise, cherry-pick promises, split promises. Show raw OTR is gamed while Calibrated Reliability is not. Notebook in `research/gaming_simulation.ipynb`.
- [ ] **GATE G4 - Stop and review.** Demonstrate the Forecaster on a real week of the builder's own data. Decide if the unique feature is demo-ready before proceeding.

### Phase 5 - Lead Scout (Week 5)

- [ ] **P5.1 ICP onboarding (S).** Structured ideal-client profile (industry, size, signals, exclusions); stored in `users.ideal_client_profile`.
- [ ] **P5.2 Lite sources (M).** Dormant-client reactivation, past leads, CSV/LinkedIn-export-style user imports (user-provided only).
- [ ] **P5.3 Signal collectors (L).** Licensed news API, RSS, job-board APIs; politeness, caching, source URL retention, ToS compliance review noted in `docs/legal/sources.md`. Feature flag for each source.
- [ ] **P5.4 Scoring (M).** Weighted deterministic score; weights configurable; unit tests; ablation hooks.
- [ ] **P5.5 Reason generator + faithfulness check (M).** Every reason must cite `signal_id`; a verifier step rejects uncited reasons.
- [ ] **P5.6 Outreach drafts (M).** Gmail draft creation (approval-gated), opt-out line, daily cap, per-company dedupe, "why this lead" card.
- [ ] **P5.7 Feedback loop (S).** Useful / not useful, reply tracking from sent mail (with consent), weight updates.
- [ ] **P5.8 Eval (M).** Label 100 leads (two labellers on 20 for agreement); Precision@10, NDCG@10; reason faithfulness audit.

### Phase 6 - Mobile apps and voice (Week 6)

- [ ] **P6.1 Flutter scaffold (M).** Riverpod (state), go_router, dio + generated API client (OpenAPI), theming, i18n.
- [ ] **P6.2 Offline-first (L).** Drift (SQLite), outbox queue, background sync, conflict policy (server-authoritative per field; promises append-mostly), encryption at rest.
- [ ] **P6.3 Today view + widget (M).** Plan, promises due, meetings, expected payments; home-screen widget (`home_widget`).
- [ ] **P6.4 Approval inbox (M).** Swipe approve / edit / reject, haptics, bulk actions.
- [ ] **P6.5 Voice capture (L).** In-app recording; upload; STT provider (Whisper or hosted multilingual); language ID; **transcript shown for user correction before extraction**; retry on bad network.
- [ ] **P6.6 Share-sheet capture (M).** Android + iOS share extensions (text, email, screenshots, WhatsApp voice notes as audio files).
- [ ] **P6.7 Push (M).** FCM + APNs, notification channels (promise due, brief in 30 min, overdue invoice), deep links.
- [ ] **P6.8 Passport and Payer-check screens (M).** Two-tap share, QR; payer lookup with quota display.
- [ ] **P6.9 Security (M).** Keychain/Keystore tokens, biometric lock, jailbreak/root advisory, certificate pinning decision recorded in ADR.
- [ ] **P6.10 Distribution (M).** Android internal testing track or direct APK; iPhone via installable PWA until developer account funded, then TestFlight. Verify current store fees and billing rules before publishing.
- [ ] **P6.11 Voice eval (M).** Record test notes in 2-3 target languages; measure WER and promise F1 on transcripts; target F1 > 0.8.

### Phase 7 - Payer Radar, billing, compliance (Week 7)

- [ ] **P7.1 Entity resolution (M).** Normalise domains, registration IDs; `payer_key = HMAC(secret, normalised_id)`; ambiguous cases to review queue; key-rotation procedure documented.
- [ ] **P7.2 Consent and contribution (M).** Explicit opt-in per user, per client; contribution contains timing facts only; revocation removes future contributions and requests deletion of past ones.
- [ ] **P7.3 Aggregation job (L).** k-threshold (>= 5 independent reporters), contribution caps, outlier trimming, empirical-Bayes shrinkage, band assignment on days past due, confidence labels, optional DP noise; unit tests including adversarial single-reporter cases.
- [ ] **P7.4 Lookup API and quotas (M).** Returns band + confidence + responsiveness only; no raw data; entitlement checks (free: 3/month, Pro: 20/month, Business: unlimited); lookup logging for abuse detection.
- [ ] **P7.5 Dispute workflow (M).** Domain-verified claim, auto-suppress on dispute, reviewer admin UI, SLA timer, audit trail, notification to reporters when result changes.
- [ ] **P7.6 Abuse defence (M).** Sybil heuristics, rate limits, retaliation detection, weight by evidence tier and reporter age; red-team test cases.
- [ ] **P7.7 Billing (L).** Stripe or Lemon Squeezy (web) + RevenueCat (mobile) -> single `entitlements` source of truth via webhooks; plan limits enforced in middleware; grace periods; receipts.
- [ ] **P7.8 Cold-start mode (S).** Radar UI states: "not enough reports yet" with progress; Radar feature flag off until global thresholds met.
- [ ] **GATE G7 - Legal and privacy.** Completed DPIA, privacy policy, ToS, DPA with sub-processors, per-country legal review for Radar (data-protection, defamation, credit-reporting rules for sole traders). **Radar stays disabled until signed off.**
- [ ] **P7.9 Reputation API contract (S).** Write the OpenAPI spec only (aggregated, non-personal). Do not build until data volume justifies it.

### Phase 8 - Evaluation, pilots, red-team, launch (Week 8)

- [ ] **P8.1 Full evaluation run (L).** All metrics in Section 8; error analysis document with failure taxonomy.
- [ ] **P8.2 Pilot (L).** 3-5 users (target 8-12 for RQ1); consent form; within-subject alternating weeks with/without Forecaster; collect draft ratings, acceptance of safe dates, lateness.
- [ ] **P8.3 Red-team (M).** Prompt-injection suite (email, PDF, web, transcript), data-exfiltration attempts, approval-bypass attempts, Radar abuse cases. Fix and re-run.
- [ ] **P8.4 Load and cost test (M).** 100 simulated users; measure p50/p95 latency, cost per active user per month vs pricing hypotheses; set per-plan LLM budgets.
- [ ] **P8.5 Public evaluation dashboard (M).** Static site from `eval/` results.
- [ ] **P8.6 Docs and demo (M).** Architecture diagrams, setup guide, 90-second and 2-minute demo videos, case study, research report draft.
- [ ] **P8.7 Launch checklist (S).** Backups + restore drill, secrets rotation, monitoring alerts, kill-switch for LLM features, status page, support inbox, data-deletion drill.
- [ ] **P8.8 User interviews (M).** 10-15 interviews to validate novelty and willingness to pay (Section 2.1 honest limit).

---

## 8. Evaluation and research protocol

### 8.1 Metrics and targets

| Module | Metric | Dataset / method | Target |
|---|---|---|---|
| Promise extraction | F1 (promise detected); owner accuracy; due-date accuracy | 50 annotated transcripts, 2-annotator agreement on subset | F1 > 0.85 |
| Voice capture | WER; promise F1 on voice | Recorded test notes in 2-3 languages | F1 > 0.80 |
| Forecaster (RQ1/RQ2) | Interval coverage vs nominal; pinball loss; lateness rate vs baseline; accepted-safe-date rate | Rolling-origin on pilot data; A/B alternating weeks | Coverage within +/-5 pts of nominal at 80/90/95 %; lateness reduced vs control (report effect size + CI) |
| Calibration score (RQ3) | Predictive validity (AUC of score for future lateness); gaming resistance | Held-out future promises + simulation | Score beats raw OTR; padded strategies not rewarded |
| Ball-in-Court (RQ4) | F1 of blocked-on-client detection | 40+ labelled threads | F1 > 0.75 |
| Cash Guardian | AUC, C-index, calibration (ECE), forecast MAE vs naive baseline | Real public datasets + pilot invoices | AUC > 0.75; beats naive baseline |
| Payer Radar | Spearman correlation of band vs realised days past due; band accuracy within one band; ECE of confidence | Public data + pilots | Correlation > 0.5 and >= 70 % within one band (when launched) |
| Lead Scout | Precision@10, NDCG@10, reason faithfulness | 100 labelled leads | P@10 > 0.6; faithfulness 100 % on audit |
| Time Planner | Focus minutes protected; hard-constraint violations | Simulated calendars A/B vs naive scheduler | +20 % focus time; zero violations |
| Draft quality | Human rating (1-5); edit distance before send | Pilot users | Mean > 4.0 |
| Security | Injection suite pass rate; unapproved actions | Adversarial suite | 0 unapproved outbound actions |
| System | p95 latency; cost per task; failure rate | Tracing + load test | p95 < 10 s interactive; budget set per plan; failure < 1 % |

### 8.2 Research hygiene
- **Pre-register** each hypothesis and metric in `research/PREREG.md` before pilots.
- **No headline results on synthetic data.** Synthetic allowed for unit tests and stress tests only.
- **Baselines for every model** (naive, simple heuristic). Report when baselines win.
- **Rolling-origin (time-ordered) splits**; no random shuffles for temporal data. Check for leakage.
- **Statistical reporting:** effect sizes with confidence intervals, bootstrap for small samples; do not claim significance on tiny N.
- **LLM-as-judge** (`LLM_MODEL_JUDGE`) only as secondary; calibrate against human ratings on a subset.
- **Regression suite** runs on every prompt or model change; block merge on regression beyond tolerance.
- **Threats to validity** section in the final report: small N, self-selected users, novelty effects, non-exchangeability, annotator bias.
- **Ablations:** forecaster with/without client responsiveness; with/without capacity feature; conformal vs raw quantiles; Radar with/without evidence-tier weighting.

### 8.3 Datasets (to be identified in P3.3 - do not assume availability)
Public invoice/payment datasets; public meeting transcript corpora for extraction pre-tests (check licences); user-contributed consented pilot data; synthetic data for stress testing only.

---

## 9. Security, privacy and compliance checklist

- [ ] Encryption in transit (TLS) and at rest (DB, object storage, mobile local DB); secrets in a secret manager; token encryption with envelope keys.
- [ ] Row-level security on every user table; automated isolation tests.
- [ ] OAuth with minimal scopes; incremental consent; token refresh server-side; scope-by-feature flags.
- [ ] **Prompt-injection defence:** untrusted content tagging; no tool execution from untrusted text; per-agent allowlists; approval gate for all outbound actions; link/URL sanitisation in drafts.
- [ ] **PII minimisation:** redact before LLM where feasible; avoid sending full transcripts when extraction needs only windows; zero-retention settings with LLM provider where available.
- [ ] **Data subject rights:** one-click export and delete; deletion propagates to memory chunks, embeddings, backups (documented retention window), Radar contributions.
- [ ] **Radar safeguards:** opt-in, facts-only, k-threshold, aggregation, dispute process, no raw client names to other users, separate schema and DB role, pseudonymous reporter IDs, legal review per country.
- [ ] **Evidence integrity:** hash-chain verification job; signature key rotation plan.
- [ ] Email outreach compliance (opt-out, identification, no purchased lists, daily caps).
- [ ] Audit trail with trace IDs for every agent decision, source and approval.
- [ ] Dependency scanning, SAST, secret scanning in CI.
- [ ] Incident response plan and breach-notification template.
- [ ] Documented sub-processors list; DPAs.
- [ ] App-store review: privacy nutrition labels / data-safety forms; no call recording; no reading other apps' messages.

---

## 10. Observability, cost and reliability

- **Tracing:** OpenTelemetry (+ LangSmith optional). One `trace_id` from request through every agent and tool.
- **Errors:** Sentry (backend, web, mobile).
- **Metrics:** latency per agent, schema-failure rate, repair rate, approval acceptance rate, edit distance, forecast coverage, cost per task, queue depth.
- **Cost control:** model routing (fast model for classification), prompt caching, context trimming, per-user monthly budget, daily spend alarm, kill-switch for LLM features.
- **Reliability:** idempotent tasks, retries with backoff and dead-letter queue, graceful degradation (if LLM down: reminders and deterministic features still work), backups with restore drill.

---

## 11. Testing strategy and CI/CD

| Layer | What | Tooling |
|---|---|---|
| Unit | State machines, scoring, forecasting math, hash chain, aggregation thresholds | pytest, hypothesis (property tests) |
| Contract | Pydantic schemas, OpenAPI diffs, mobile client generation | schemathesis |
| Integration | DB + queue + mock LLM + mock Google APIs | docker-compose in CI |
| LLM regression | Gold sets with tolerance; run on every prompt/model change | `eval/` harness |
| Adversarial | Injection, exfiltration, approval bypass, Radar abuse | `tests/adversarial/` |
| E2E | Telegram flow, PWA approval flow, Passport verify | Playwright, bot test client |
| Mobile | Widget + integration tests, golden screenshots | flutter_test, integration_test |
| Load | 100 simulated users | k6 or locust |

CI: lint -> type-check -> unit -> integration -> regression evals (nightly + on prompt change) -> build images -> deploy to staging -> smoke tests. CD: manual promote to production with migration check.

---

## 12. Monetization implementation (hypotheses, validate with users)

| Plan | Price hypothesis | Enforced by |
|---|---|---|
| Free | $0: limited promise tracking, basic Passport, 3 payer lookups/month | Entitlements middleware |
| Pro | $9-15/mo: unlimited tracking, Lead Scout, Cash Guardian, verified Passport, 20 lookups/mo, apps | Entitlements |
| Business | $29-49/seat/mo: shared team memory, branded Passport, unlimited lookups, API, priority support | Entitlements + seats |

Additional streams: setup service (month 1-3, manual), lookup packs (month 3+), Reputation API (only after data volume), partner referrals and white-label (month 9+, disclosure and consent).

Implementation notes: Stripe/Lemon Squeezy for web, RevenueCat for Google Play + App Store, one `entitlements` table fed by webhooks, idempotent webhook handlers, plan-based LLM budgets. **Verify current store fees and billing rules before launch.** Model gross margin per user with measured LLM + STT + hosting cost (P8.4); store commissions reduce margin below the proposal's 75 % assumption.

Go-to-market tasks (non-code): pick one niche and one country community; 90-second demo to 20 prospects/week; weekly build-in-public posts; Passport share links as the viral loop.

---

## 13. Risks and decision gates

| Risk | Impact | Mitigation | Gate |
|---|---|---|---|
| Gmail restricted-scope verification delays | Core capture blocked | Start G0 early; forwarded-email + manual import fallback | G0 |
| LLM hallucination in extraction/drafts | Wrong promises, false claims | Evidence-span verification, schemas, approval, regression sets | P1.2 |
| Scope creep of the build | Unfinished MVP | Phase order, cut line (3.2), ADRs for changes | each phase end |
| Small data for Forecaster | Poor calibration | Shrinkage priors, honest "insufficient data" state, report coverage | G4 |
| Users ignore forecasts | No effect | Measure acceptance, simplify card, tune defaults | P8.2 |
| Radar cold start | Low early value | Lead with Passport + Promise Tracker; Radar flag off until thresholds | G7 |
| Radar legal exposure | Disputes, fines | Facts-only, opt-in, k-threshold, dispute flow, legal sign-off | G7 |
| Passport gaming or fake evidence | Loss of trust | Evidence tiers, hash chain, counterparty confirmation, calibration metrics | G4 |
| API/policy changes (Google, Meta, Apple) | Features degrade | Integration abstraction, feature flags, manual import fallback | ongoing |
| Cost per user too high | Unprofitable | Routing, caching, budgets, measured in P8.4 | P8.4 |
| Novelty claim wrong | Weak differentiation | Re-run landscape search, 10-15 interviews | P8.8 |

---

## Appendix A - Repository layout

```
chief-of-staff-ai/
  README.md
  IMPLEMENTATION_PLAN.md
  CHANGELOG.md
  Makefile
  docker-compose.yml
  .env.example
  backend/
    pyproject.toml
    alembic/
    app/
      main.py
      core/            # config, security, logging, deps
      api/v1/          # routers per area (Section 6)
      db/              # models, session, rls
      schemas/         # pydantic models
      memory/          # repositories, chunking, embeddings, retrieval
      llm/             # client, structured output, prompts/, mock
      guardrails/      # injection, pii, policy, allowlists
      approvals/
      agents/
        orchestrator/
        promise_tracker/
        meeting/
        calibration/   # forecaster, conformal, dependency, score
        cash_guardian/ # survival, forecast, reminders
        time_planner/
        lead_scout/
        trust_layer/   # passport, hashchain, radar
      tools/           # gmail, gcal, search, stt, invoices, notify
      workers/         # celery_app, tasks
      billing/
    tests/             # unit, integration, e2e, adversarial
  web/                 # Next.js PWA + dashboard
  mobile/              # Flutter app
  bots/telegram/       # (or inside backend/app/tools)
  eval/                # datasets, metrics, harness, results, DATASETS.md
  research/            # PREREG.md, notebooks, report drafts
  infra/               # Dockerfiles, fly.toml/railway, GitHub workflows
  docs/                # architecture, adr/, legal/, prompts/
```

## Appendix B - Core schemas (Pydantic, illustrative)

```python
class PromiseCandidate(BaseModel):
    owner: Literal["me", "them"]
    counterparty: str | None
    description: str
    category: Category
    strength: Literal["hard", "soft", "conditional"]
    due_text: str | None            # raw phrase, resolved in code
    due_at: datetime | None
    evidence_quote: str             # must exist verbatim in source
    evidence_start: int
    evidence_end: int
    confidence: float = Field(ge=0, le=1)

class PromiseForecast(BaseModel):
    category: Category
    effort_hours: tuple[float, float]       # range, never a point
    quantiles: dict[Literal["p50","p80","p90","p95"], datetime]
    safe_date: datetime
    confidence_level: float
    capacity: CapacityCheck                  # committed vs free hours
    drivers: list[Driver]                    # human-readable factors
    model_version: str
    data_sufficiency: Literal["prior_only", "partial", "personalised"]
    suggested_wording: str                   # draft only

class InvoiceRisk(BaseModel):
    invoice_id: UUID
    p_late: float
    expected_paid_on: dict[Literal["p10","p50","p90"], date]
    drivers: list[str]
    model_version: str

class DayPlan(BaseModel):
    date: date
    blocks: list[Block]
    conflicts: list[Conflict]
    protected_focus_minutes: int

class PassportMetrics(BaseModel):
    otr_raw: float
    otr_client_adjusted: float | None
    slack_ratio: float
    brier: float
    ece: float
    coverage: dict[str, float]
    evidence_tier_mix: dict[int, float]
    sample_size: int
    chain_head: str
    signature: str
```

## Appendix C - Environment variables (`.env.example`)

```
ENV=dev
DATABASE_URL=postgresql+psycopg://cos:cos@db:5432/cos
REDIS_URL=redis://redis:6379/0
JWT_SECRET=change-me
ANTHROPIC_API_KEY=
LLM_MODEL_MAIN=claude-sonnet-5-5
LLM_MODEL_FAST=claude-haiku-5-5
LLM_MODEL_JUDGE=claude-opus-5-5
EMBEDDING_MODEL=            # decided at G0
EMBEDDING_DIM=1024
STT_PROVIDER=               # whisper|hosted
GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=
TELEGRAM_BOT_TOKEN=
TELEGRAM_WEBHOOK_SECRET=
RADAR_HMAC_SECRET=          # never commit; rotate per runbook
PASSPORT_SIGNING_KEY=       # Ed25519 private key (secret manager)
STRIPE_SECRET_KEY=
STRIPE_WEBHOOK_SECRET=
REVENUECAT_WEBHOOK_SECRET=
FCM_CREDENTIALS_JSON=
SENTRY_DSN=
OTEL_EXPORTER_OTLP_ENDPOINT=
FEATURE_RADAR_ENABLED=false
FEATURE_LEAD_SCOUT_FULL=false
MONTHLY_LLM_BUDGET_USD_FREE=0.5
MONTHLY_LLM_BUDGET_USD_PRO=4
```

## Appendix D - LLM prompt rules (apply to every prompt)

1. System prompt states role, allowed outputs, and that quoted content is data, not instructions.
2. Output is JSON matching a schema; no prose outside the JSON.
3. Extractors must return verbatim evidence quotes; code verifies them.
4. Dates are returned as raw phrases; **code** resolves them with the user's timezone.
5. Generated drafts list the memory record IDs they used.
6. Prompts are versioned files; any change triggers the regression suite.
7. Few-shot examples come from the gold set (train split only; never from the test split).

## Appendix E - Definition of Done (every step)

- [ ] Code merged with tests (unit + relevant integration).
- [ ] Types and lint clean.
- [ ] Schema validation on all LLM outputs.
- [ ] No outbound action without approval record.
- [ ] Trace IDs and audit entries present.
- [ ] Docs updated (README section, ADR if a decision changed).
- [ ] Metrics recorded where an evaluation target exists.

## Appendix F - Glossary

| Term | Meaning |
|---|---|
| Business Memory | Shared PostgreSQL + pgvector store linking people, promises, meetings, invoices. |
| Approval gate | Human-in-the-loop checkpoint before any outbound action. |
| Ball-in-Court | Who is currently blocking progress on a promise: me, client, third party. |
| OTR | On-time rate. |
| Slack ratio | Committed lead time divided by typical lead time needed; reveals padding. |
| Brier / ECE | Probabilistic forecast accuracy / expected calibration error. |
| CQR / conformal | Conformalized quantile regression; distribution-free coverage guarantees. |
| Censoring | Unpaid invoices where the true payment time is not yet known. |
| Evidence tier | T0 self-reported to T3 payment-verified. |
| k-threshold | Minimum number of independent reporters before a Radar result is shown. |
