# AcademiaAI (PROJECT-02) — Senior Engineering Audit & Remediation Plan

**Project:** AcademiaAI (`PROJECT-02`)  
**Audience:** Self-review, mentors, recruiters, security-conscious evaluators  
**Standard:** 10-year senior/staff engineer bar — secure-by-default, reproducible, measurable, production-ready  
**Goal:** Convert PROJECT-02 from a high-risk prototype into a credible, defensible EdTech/AI integrity platform.

---

## 1) Executive Verdict

### Current state (honest)
PROJECT-02 has an interesting domain (academic integrity: plagiarism/AI detection, paraphrasing, grammar, documents) and a reasonable stack (Django/DRF + React/Vite-ish frontend + Postgres/Redis/Celery). But it currently carries **critical security debt**, **repo hygiene problems**, and **documentation-heavy / evidence-light** signals. The existing `COMPREHENSIVE_IMPROVEMENTS_ROADMAP.txt` is useful, but a roadmap alone is not a quality signal — evaluators want fixes, tests, and deployed proof.

### After remediation, an evaluator should see
- Zero known critical secrets in git/history; security controls enabled and tested.
- Clean repo structure, conventional commits, CI gates, release tags.
- Core features (plagiarism/AI detection/document workflow) with evaluation metrics and clear limitations.
- Deployed demo, architecture docs, runbooks, and polished README.

### Shortlist impact
| Before | After |
|---|---|
| “Security risks and unfinished cleanup.” | “Security-aware engineer who can remediate real issues.” |
| “Lots of planned features, little proof.” | “Focused, measured, deployed product.” |
| “Course-project vibes.” | “Production-minded platform.” |

---

## 2) Evidence-Based Findings (from current workspace)

### 2.1 Repository & history
- **No git repo at `PROJECT-02` root** in our earlier scan (`git:no`). Subfolders may contain artifacts, but the project is not presented as a clean, single versioned product.
- **Committed/generated artifacts present:** `backend/venv`, `backend/__pycache__`, `backend/.pytest_cache`, `frontend/node_modules`, `frontend/dist`, `frontend/.git` (nested git signal) observed. This is a major hygiene red flag.
- **`.env` file present in backend**. `.env.example` exists — good — but actual `.env` must not be tracked.
- **Planning docs dominate:** `COMPREHENSIVE_IMPROVEMENTS_ROADMAP.txt`, `PROJECT_2_ADVANCED_UPGRADE_PLAN.txt`, `DESIGN.md`. Useful, but must be balanced by shipped code quality.

### 2.2 Critical security findings (from roadmap + code scan)
The roadmap itself identifies critical issues — these must be treated as P0 incidents, not backlog:

| Finding | Evidence | Severity | Required action |
|---|---|---:|---|
| Hardcoded DB password in VCS | Roadmap cites `docker-compose.yml:11`, `base.py:100` | P0 | Rotate password, remove from code/history, use env/secret manager |
| JWT blacklist not functional | Roadmap cites `base.py:185`; settings show blacklist app included now but verify runtime/migrations | P0 | Confirm `rest_framework_simplejwt.token_blacklist` in INSTALLED_APPS, migrations applied, `BLACKLIST_AFTER_ROTATION=True`, tests pass |
| Account lockout bypass by email case | Roadmap cites `accounts/lockout.py:48-50` | P0 | Normalize identifier with `.strip().lower()`; add regression tests |
| Race condition in scan counting | Roadmap cites `accounts/models.py:50-52` | P0 | Use `F()` updates / DB constraints / transactions; add concurrency test |
| `.env` in working tree | observed | P0 | Ensure untracked, scrub history if ever committed, rotate secrets |

> **Note:** Some findings may already be partially fixed in code. Do not assume — verify with tests and `git blame`/runtime checks. Close each item with evidence.

### 2.3 Architecture & code quality
- **Backend shape:** Django 5.x, DRF, SimpleJWT, Celery, Redis, Postgres, Sentry, drf-spectacular. Good baseline.
- **Apps/modules:** `accounts`, `plagiarism`, `documents`, `lti`, `core`, `services`, `ml`, `tests`. Domain-relevant; verify boundaries and ownership.
- **Settings maturity:** env-driven config, JWT/cookie settings, Sentry filter for health checks, throttle rates — positive signs. But confirm no insecure defaults in production.
- **Cache fallback to LocMemCache** when Redis unavailable (`base.py`). Convenient for dev; dangerous for multi-instance prod. Production should **fail fast** or require Redis.
- **Celery routing/acks late/reject on worker lost** — good reliability signals. Need Flower/metrics and idempotent tasks.
- **Frontend:** React 19 + Vite 7 + Tailwind 4 + React Router + TanStack Query — modern stack. But `frontend/.git` and `dist/node_modules` presence suggests packaging mess.
- **Frontend README is default Vite template** — must be replaced with real project docs.

### 2.4 Testing & quality gaps
- CI workflow exists (`.github/workflows/ci.yml`) — good start. Verify it runs on current repo layout.
- `pytest.ini`, `pyproject.toml`, coverage config present. Need enforced coverage threshold for core modules.
- No visible ML evaluation artifacts/benchmarks in README.
- No E2E tests visible for critical user flow (upload -> scan -> report).

### 2.5 Product/demo gaps
- No live demo URL.
- No screenshots/GIFs/architecture diagram.
- No clear “what is implemented vs planned” matrix.
- Domain risk: plagiarism/AI detection claims can be legally/ethically sensitive. Must include limitations, false-positive warnings, and “assistive tool” disclaimer.

---

## 3) Target Architecture (Scoped Flagship)

### 3.1 MVP scope (demo-ready)
| Capability | Include in flagship demo | Notes |
|---|---|---|
| Auth & user profile | Yes | Secure JWT/cookie auth, email verification/reset |
| Document upload & management | Yes | PDF/DOCX/TXT, size/type validation, storage |
| Plagiarism/similarity scan | Yes | Clear scoring, sources/citations, report export |
| AI-content detection | Yes, if measurable | Show confidence + limitations; no absolute claims |
| Paraphrase/grammar assist | Optional | Only if quality and safety are acceptable |
| LTI integration | Defer | Keep behind flag unless fully tested with sandbox |
| Admin/analytics | Basic | Usage, scan history, system health |

### 3.2 Reference architecture
```mermaid
flowchart LR
  U[Student/Instructor] --> FE[React + Vite Frontend]
  FE --> API[Django DRF API]
  API --> PG[(PostgreSQL)]
  API --> R[(Redis Cache/Broker)]
  API --> Q[Celery Workers]
  Q --> ML[ML/NLP Services]
  Q --> EXT[External APIs / Search Providers]
  Q --> PG
  API --> OBJ[File Storage]
  API --> OBS[Sentry + Logs + Metrics]
```

### 3.3 Design principles
- **Security before features.** No public demo with known P0s.
- **Assistive, not accusatory.** AI/plagiarism outputs are probabilistic; UI must communicate uncertainty.
- **Deterministic audit trail.** Every scan has input hash, model/version, timestamp, config, and result.
- **Idempotent async jobs.** Scans/reports must tolerate retries without duplicate billing/counting.
- **Data minimization.** Store only necessary document text/metadata; define retention policy.

---

## 4) Security Remediation Plan (P0)

### P0 — Immediate (blocker for any public sharing)
1. **Secret incident response**
   - Rotate DB password, Django `SECRET_KEY`, `JWT_SIGNING_KEY`, email/API keys, Sentry DSN if needed.
   - Replace hardcoded passwords in `docker-compose.yml`, settings, docs.
   - Search git history for secrets: `git log --all -S 'Swaraj@123'` (and other patterns).
   - Purge with `git filter-repo`; invalidate old credentials.
   - Add pre-commit secret scanning (`detect-secrets`/gitleaks).

2. **JWT blacklist & auth correctness**
   - Verify `rest_framework_simplejwt.token_blacklist` in `INSTALLED_APPS`.
   - Run migrations; confirm `OutstandingToken/BlacklistedToken` tables.
   - Confirm `ROTATE_REFRESH_TOKENS=True`, `BLACKLIST_AFTER_ROTATION=True`.
   - Add tests: logout blacklists, rotated refresh rejected, old access behavior documented.

3. **Lockout normalization**
   ```py
   def _normalize_identifier(identifier: str) -> str:
       return identifier.strip().lower()
   ```
   Apply to all lockout/cache key paths. Add tests for case, whitespace, unicode-equivalent emails.

4. **Atomic scan counting / quota enforcement**
   ```py
   from django.db.models import F
   User.objects.filter(pk=user.pk, scans_this_month__lt=limit).update(scans_this_month=F('scans_this_month') + 1)
   ```
   Enforce at DB/service layer inside transaction; handle race with retry/conflict response.

5. **File upload hardening**
   - Validate extension, MIME, magic bytes (`python-magic`), size limit.
   - Store outside web root; randomize filenames; scan content type.
   - For PDF/DOCX parsing, handle malformed files safely; set timeouts.

6. **Production settings hardening**
   - `DEBUG=False`, strict `ALLOWED_HOSTS`, strict CORS/CSRF.
   - `SECURE_SSL_REDIRECT`, HSTS, secure cookies, `X_FRAME_OPTIONS=DENY`, content-type nosniff.
   - Remove LocMemCache fallback in production; require Redis/Postgres.

### P1 — High priority
- Dependency audit (`pip-audit`, `npm audit`), Dependabot.
- Rate limit all auth/sensitive endpoints; verify DRF throttle + lockout interplay.
- IDOR tests for documents/scans/reports.
- SSRF protection if fetching external URLs.
- Prompt injection/content sanitization for LLM-powered features.
- Audit logs for auth, scan creation, export, admin actions.

---

## 5) Git & Repo Hygiene Remediation

### Target layout
```
academiaai/
  backend/
  frontend/
  docs/
    architecture.md
    threat-model.md
    eval/
    runbooks/
  .github/workflows/
  docker-compose.yml
  docker-compose.prod.yml
  .env.example
  README.md
  CHANGELOG.md
  LICENSE
```

### Actions
1. **Create single canonical repo** at `PROJECT-02` root. Remove nested `frontend/.git` after preserving needed history (or merge carefully).
2. **Purge artifacts:** `venv`, `node_modules`, `dist`, `__pycache__`, `.pytest_cache`, `.coverage`, logs, media uploads.
3. **Rewrite history if secrets were committed.** Treat as credential leak.
4. **Conventional commits + protected main + PR CI.**
5. **Add missing governance files:** `SECURITY.md`, `CONTRIBUTING.md`, issue/PR templates, CODEOWNERS.
6. **Move roadmap into tracked docs** (`docs/roadmap.md`) and convert to GitHub issues/milestones.

### Verification commands
```powershell
git ls-files | Select-String -Pattern "venv/|node_modules/|dist/|__pycache__|\.env$|\.pyc$"
git grep -n "Swaraj@123\|SECRET_KEY=\|JWT_SIGNING_KEY="
```

---

## 6) Backend Remediation Plan

| Area | Current gap | Fix | Acceptance criteria |
|---|---|---|---|
| Auth | P0 lockout/JWT issues | Normalize lockout keys, enable blacklist, add auth tests | Regression tests cover case-bypass and token revocation |
| Quotas/scans | Race condition | Atomic DB updates + constraints | Concurrency test proves limit cannot be exceeded |
| Settings | Dev-friendly fallbacks | Split base/dev/prod; prod requires Redis, secure cookies, strict hosts | `check --deploy` passes in prod config |
| Plagiarism/AI detection | Claims without eval | Build labeled eval set, report precision/recall/F1, confidence calibration | README includes metrics + limitations |
| Celery | Reliability/visibility | Idempotent tasks, retries/backoff, Flower, task events | Duplicate task execution causes no double-count |
| File pipeline | Parsing risks | Magic-byte validation, size/time limits, safe parsers, temp file cleanup | Malformed/crafted files fail safely |
| API docs | Present but needs polish | Ensure schema accurate, examples, auth docs, error schemas | `/api/schema/` clean; Swagger usable |
| Tests | Need depth | Unit+integration+security tests; factory_boy/faker; coverage gate | >=70% on core apps; P0s have regression tests |

### Backend commands
```powershell
cd backend
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py makemigrations --check --dry-run
python manage.py check --deploy
pytest -q --cov=accounts --cov=plagiarism --cov=documents --cov=core --cov-report=term-missing
```

---

## 7) Frontend Remediation Plan

| Area | Gap | Fix | Acceptance criteria |
|---|---|---|---|
| Repo hygiene | `dist`, `node_modules`, nested `.git` | Remove from tracking, proper `.gitignore`, single repo | Clean clone builds from source |
| README | Default Vite template | Replace with real product docs | Reviewer understands app in 30s |
| Auth UX | Token/cookie flow clarity | Align with backend cookie JWT; handle refresh/401/logout cleanly | No silent auth failures; tests cover |
| Upload/scan flow | Core user journey | Clear progress states, error handling, report view/export | End-to-end scan flow demoable |
| Type safety | Runtime unknowns | Strict TS, API response schemas (zod), typed query hooks | `tsc --noEmit` clean |
| Testing | Minimal | Vitest/RTL for components/hooks; Playwright E2E for upload->scan->report | CI runs tests |
| Accessibility | Unknown | Labels, keyboard nav, focus management, contrast, ARIA for status | Lighthouse a11y >= 90 |

### Frontend commands
```powershell
cd frontend
npm ci
npm run lint
npm run typecheck   # add script if missing
npm test -- --run
npm run build
```

---

## 8) AI/ML Evaluation Plan (critical for credibility)

### 8.1 What to measure
| Feature | Metric | Notes |
|---|---|---|
| Plagiarism/similarity | Precision, recall, F1, false positive rate | Use curated/paraphrased/public-domain test sets; document dataset limits |
| AI detection | AUROC, calibration, FPR at chosen threshold | Never claim 100% certainty; show confidence bands |
| Paraphrasing | Semantic preservation, readability delta, toxicity/safety checks | Human rubric sample |
| Citation/grammar | Accuracy on benchmark set | Track per-language/domain if applicable |

### 8.2 Evaluation artifacts to add
- `docs/eval/methodology.md` — datasets, labeling, metrics, limitations.
- `docs/eval/results.md` — table of results by model/version/date.
- `scripts/eval_*.py` — reproducible evaluation commands.
- CI smoke eval on small fixed set (fast) + nightly full eval (optional).

### 8.3 Responsible AI guardrails
- UI language: “likely AI-generated”, “similarity detected”, not “guilty”.
- Show evidence/snippets/sources for flags.
- Provide appeal/override workflow in product design.
- Log model version and prompt/config for every prediction.

---

## 9) Observability & SRE

- **Sentry:** backend, Celery, frontend; release = git SHA; scrub PII.
- **Structured logs:** request_id, user_id, scan_id, task_id, latency, model version.
- **Metrics:** scan throughput, queue depth, task failure rate, p95 scan latency, false-positive feedback rate.
- **Health:** `/api/health/live`, `/api/health/ready` checking DB/Redis/Celery/workers.
- **Backups:** Postgres backups, restore drill, document retention/deletion policy.
- **Runbooks:** secret leak, Celery backlog, scan provider outage, DB migration failure.

---

## 10) CI/CD Target

### CI (PR gate)
- Backend: ruff, black --check/isort --check (or ruff format), pytest+coverage, pip-audit, bandit, `manage.py check --deploy`.
- Frontend: eslint, tsc, tests, build, npm audit.
- Repo: gitleaks/detect-secrets, Trivy, CodeQL, Docker build smoke.
- Block merge on P0 security scan failures.

### CD
- Staging deploy on merge to develop/main.
- Production deploy on tag.
- Run migrations safely; post-deploy smoke tests; automatic rollback plan.

---

## 11) README / Portfolio Packaging

README must include:
1. **Clear value prop + disclaimer** (assistive academic integrity tool, not definitive judgment).
2. **Live demo + demo video + screenshots.**
3. **Architecture diagram** and data flow.
4. **Security posture** (auth, upload validation, scanning, secrets, rate limits).
5. **Evaluation metrics** and limitations.
6. **Setup** with Docker one-command.
7. **Tests/CI badges**.
8. **Roadmap** with implemented vs planned clearly separated.

### CV bullets (post-remediation)
- “Built an academic integrity platform (Django/DRF, React, Postgres, Redis, Celery) for document analysis workflows; implemented secure upload pipelines, async scanning, and report generation.”
- “Remediated critical security issues (secret exposure, JWT blacklist, lockout bypass, quota race conditions) and added regression tests, secret scanning, and CI security gates.”
- “Created evaluation harness for plagiarism/AI-detection features, reporting precision/recall/FPR and documenting model limitations to avoid overclaiming.”

---

## 12) 30/60/90 Day Execution

### Days 1–30 — Stabilize & secure
- Secret rotation/purge, .gitignore, remove artifacts.
- Fix P0 auth/lockout/race/upload issues with regression tests.
- Single clean repo structure; CI green.

### Days 31–60 — Prove quality
- Core scan flow tested end-to-end.
- Add eval harness and publish initial metrics.
- Deploy staging/demo with monitoring.

### Days 61–90 — Differentiate
- UX polish, report exports, audit trails.
- Documentation: architecture, threat model, runbooks, ADRs.
- Final CV/portfolio packaging with honest metrics.

---

## 13) Final “Evaluator Shock” Checklist

- [ ] No hardcoded secrets, no committed venv/node_modules/dist.
- [ ] P0 security findings closed with tests.
- [ ] Upload → scan → report flow works in live demo.
- [ ] AI/plagiarism outputs include evidence + confidence + limitations.
- [ ] CI enforces lint/tests/security scans.
- [ ] README has demo, architecture, eval, and setup.
- [ ] I can defend design, security tradeoffs, and model limitations in interview.