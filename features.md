# AcademiaAI — Master Implementation Plan v2
## Universal Documents · Free-Tier Quotas · Production Hardening

> **Status:** Planning document. Each phase ends with its pytest suite green and `feature-map.md` / `api-contract.md` updated.

---

## Table of Contents
1. [Decisions](#decisions)
2. [Feature 2 — Free tier: 5 attempts per feature + limit popup + plans page](#feature-2--free-tier)
3. [Feature 3 — Universal document format in → out](#feature-3--universal-documents)
4. [Feature 4 — God-level backend hardening](#feature-4--backend-hardening)
5. [Execution order (phases A–G)](#execution-order)
6. [Frontend integration checklist](#frontend-integration-checklist)
7. [Definition of done](#definition-of-done)

---

## Decisions

| # | Decision |
|---|----------|
| 1 | **5 lifetime attempts** per heavy AI tool (not monthly) |
| 2 | **Heavy tools only:** plagiarism, AI detector, humanizer, paraphraser, grammar, writing, compare, converter |
| 3 | **Mock checkout now** with a Razorpay-shaped interface — swapping later is an env var, not a rewrite |
| 4 | **Transient files** — discard after processing (no permanent storage) |
| 5 | **Core-6 exports expanded** to full format matrix |
| 6 | **Async progress polling** for long-running jobs (202 + poll) |

---

## Feature 2 — Free tier: 5 attempts per feature + limit popup + plans page

### Backend

#### New `FeatureQuota` model
- Location: `accounts/models.py` (or new `billing/models.py`)
- Fields:
  - `user` → FK to User
  - `feature_key` → choices: `plagiarism | ai_detect | humanizer | paraphraser | grammar | writing | compare | converter`
  - `used_count` → integer, default 0
  - `unique(user, feature_key)` constraint
- `FREE_ATTEMPT_LIMIT = 5` in settings
- `is_premium` → unlimited (bypass)
- Atomic increments via `F()` (same pattern as `increment_scans()`) — no race conditions
- Only **successful terminal runs** consume an attempt; validation errors, failed LLM calls, and 429s do NOT

#### Enforcement
- One shared mixin/decorator: `FeatureQuotaMixin.check(request, "humanizer")` used by all 8 heavy-tool views
- Returns a structured, distinguishable error the frontend can trap:
  ```json
  { "error": "feature_limit_reached", "feature": "humanizer",
    "used": 5, "limit": 5, "upgrade_url": "/plans" }   // HTTP 402
  ```
- Plagiarism's existing `can_scan` 50/month gate is **superseded** for free users by this rule; monthly counter stays for stats
- New `GET /api/quota/` → `{ humanizer: {used, limit}, plagiarism: {used, limit}, … }` so pages show "3 of 5 free uses left" before the wall

#### New `billing/` app (Razorpay-ready from day one)

**Model: `PaymentOrder`**
- `user` → FK
- `plan` → string
- `amount` → integer (paise)
- `currency` → string (default INR)
- `provider` → choices: `mock | razorpay`
- `provider_order_id` → string
- `status` → choices: `created → processing → succeeded | failed`
- `idempotency_key` → unique string
- `timestamps` → created_at, updated_at

**`providers.py`:**
- `PaymentProvider` interface → `MockProvider` (default via `PAYMENT_PROVIDER=mock`) and `RazorpayProvider`
- Same contract: `create_order / verify_payment / webhook`
- Swapping later is an env var, not a rewrite

**Endpoints:**
- `POST /api/payments/create/`
- `POST /api/payments/verify/`
- `POST /api/payments/webhook/` (signature verification runs for razorpay, stubbed for mock)
- Activation = idempotent: sets `is_premium=True`, `premium_expires_at=now+30d`, writes audit log

### Frontend

- `components/LimitReachedModal.tsx` — glass-card modal with usage bar ("Humanizer: 5/5 free uses used"), feature name, prominent "View plans →" button routing to `/plans`
- Global axios interceptor catches `feature_limit_reached` → opens modal automatically on every tool page (one integration point, not 8)
- `hooks/useQuota.ts` + small `x/5` chips on each tool header
- New route `/plans`: Free vs Premium pricing cards, feature-comparison table, mock checkout with real states:
  - plan select → checkout sheet (card form) → processing spinner → succeeded (confetti/toast, premium active) **or** failed (test card `4000 0000 0000 0002` declines — realistic failure path) → redirect to dashboard as premium

---

## Feature 3 — Universal document format in → out

### Canonical intermediate format
The core idea: **ingest → CanonicalDoc (typed blocks) → render**. Structure survives every round-trip instead of degrading to plain text.

**Block types:** `heading | paragraph | list | table | code | quote`

### Format Matrix

| Direction | Formats |
|-----------|---------|
| **Input (accept)** | PDF, DOCX, DOC†, ODT, RTF, TXT, MD, HTML, EPUB, PPTX, XLSX, CSV, JSON, LaTeX, RST |
| **Output (produce)** | PDF, DOCX, ODT, RTF, TXT, MD, HTML, EPUB, LaTeX, RST, CSV, JSON |

### Engine
- `pypandoc-binary` (already installed, never imported) for text formats
- `reportlab` for PDF
- `python-docx` for styled DOCX
- `pdfplumber / python-pptx / openpyxl / bs4` for ingest
- `striprtf` (only new dep)

### Caveats (shown in UI)
- † Legacy `.doc`: best-effort decode, else a clear "please re-save as .docx" error (pandoc cannot read binary .doc)
- PDF→X extracts the text layer + structure, not pixel layout
- Scanned PDFs need OCR (out of scope)
- PDF output is reportlab-rendered (clean typography, not a clone of the original design)

### Converter hub
- `/converter` page with a data-driven matrix from `GET /api/convert/matrix/`
- Sync ≤ 2 MB / 30 pages, else 202 + poll

---

## Feature 4 — God-level backend hardening

The stack is already 70% there (compose: Postgres/Redis/gunicorn/Celery/beat/Flower/nginx+TLS; Sentry init; request-ID header; prometheus `/api/metrics/`; throttles; CSP/HSTS). This phase closes the remaining gaps.

### 1. Circuit breaker + unified resilience (`services/resilience.py`)
- Failure-threshold / cool-down / half-open breaker
- Timeout + retry-with-jitter
- Applied to: Groq, LanguageTool, Crossref, OpenAlex, Semantic Scholar, CORE
- **Their #1 open audit item**

### 2. Full log correlation
- Bind `request_id`, `user_id`, `scan_id`, `task_id` into logging context (`contextvars`)
- Every log line, Sentry event, and task shares one trace ID
- Latency logging per endpoint
- Sentry traces around LLM calls
- **Their open audit item #2**

### 3. Celery production mode
- Exponential backoff + jitter retries
- Idempotent task keys (no double-charge on redelivery)
- Per-task rate limits
- New queues: `rewrites | exports | extends` + compose worker `-Q` update
- Dead-letter list with monitoring
- Result-TTL cleanup beat task

### 4. Idempotency-Key on heavy POSTs
- Applies to: scan, humanize, convert
- Redis-backed replay of the original response
- Client retries never consume a quota attempt or double-spend LLM tokens

### 5. Data protection
- `pg_dump` backup service/cron + documented restore drill
- Retention policy
- TTL cleanup for transient uploads (pairs with "discard after processing" decision)

### 6. Readiness vs liveness
- `/api/health/ready` (DB + Redis checks) wired into docker/nginx healthchecks
- `/api/health/` stays liveness

### 7. Cache-aside for expensive GETs
- History, stats
- Explicit invalidation

### 8. Security gate
- `manage.py check --deploy` + `pip-audit` / `npm-audit` in CI
- Global payload-size cap
- Prod CORS tightening
- Secret-rotation runbook

---

## Execution order

| # | Phase | Delivers |
|---|-------|----------|
| **A** | **Doc I/O foundation** — `doc_ingest`, `doc_render`, `CanonicalDoc`, `POST /api/export/`, refactor plagiarism view to shared extractor (no behavior change, tests stay green) | Features 1 + 3 base |
| **B** | **Quota system** — `FeatureQuota`, enforcement mixin, `GET /api/quota/`, `LimitReachedModal` + interceptor | Feature 2 (wall works) |
| **C** | **Plans page + mock checkout** — `/plans`, `billing/` app, mock provider, premium activation | Feature 2 (redirect target live) |
| **D** | **Humanizer flagship** — chunker, 202+poll job, dropzone, `ExportMenu` | Feature 1 flagship |
| **E** | **Universal converter** — `/api/convert/`, full format matrix, `/converter` page | Features 1 + 3 |
| **F** | **Tool rollout** — dropzone/export/quota chips on remaining 7 tools | Features 1 + 2 at scale |
| **G** | **Hardening** — resilience, correlation, Celery, idempotency, backups, readiness (items 1–2 start early since they touch every new endpoint) | Feature 4 |

> **Every phase ends with its pytest suite green + `feature-map.md` / `api-contract.md` updated.**

---

## Frontend integration checklist

- [ ] `LimitReachedModal.tsx` — glass-card modal, usage bar, "View plans →" button
- [ ] Global axios interceptor → auto-open modal on `feature_limit_reached`
- [ ] `hooks/useQuota.ts` + `x/5` chips on each tool header
- [ ] `/plans` route — Free vs Premium cards, comparison table, mock checkout flow
- [ ] `/converter` route — data-driven matrix from `GET /api/convert/matrix/`
- [ ] `ExportMenu` component — format picker for all tools
- [ ] Dropzone on all 8 heavy tools (transient upload, discard after processing)
- [ ] Async progress polling UI (202 + poll pattern)
- [ ] Error boundary with retry for lazy chunks
- [ ] Theme class applied before mount (fix flash)
- [ ] Router v7 future flags enabled
- [ ] Virtualize `UsersTable` / `ActivityStream`

---

## Definition of done

A phase is complete when **all** of the following hold:

1. ✅ All existing tests still pass (`pytest` + `vitest run`)
2. ✅ New feature has dedicated tests (unit + integration)
3. ✅ `feature-map.md` updated with new endpoints/pages
4. ✅ `api-contract.md` updated with request/response shapes
5. ✅ No regressions in the 8 heavy tools
6. ✅ Quota enforcement verified (free user hits 402 at 6th attempt)
7. ✅ Premium activation verified (mock checkout → `is_premium=True`)
8. ✅ Document round-trip verified (e.g., DOCX → CanonicalDoc → PDF)
9. ✅ Health checks pass (`/api/health/ready` returns 200)
10. ✅ `manage.py check --deploy` passes with no warnings