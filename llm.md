# Ultimate LLM Integration Plan — God-Level Developer Edition

## Executive Summary
This plan defines a comprehensive, production-grade LLM integration architecture for AcademiaAI that is **deterministic**, **resilient**, **evaluable**, and **privacy-first**. It moves beyond simple API calls into a full lifecycle management system with golden-set evaluation, auto-promotion/rollback, and user-controlled data retention.

---

## 1. LLM Service Architecture

### 1.1 Multi-Model Chain Design
The system employs a **three-model cascade** with explicit fallback logic:

| Position | Model | Purpose | Characteristics |
|----------|-------|---------|----------------|
| Primary | `openai/gpt-oss-120b` | Reasoning, complex analysis | High cost, high capability, slowest |
| Secondary | `qwen/qwen3.5-9b` | Fast worker, candidate generation | Medium cost, medium capability, fast |
| Tertiary | `qwen/qwen3.8-27b` (or env-configurable) | Fallback when primary/secondary unavailable | Legacy support, deterministic |

**Key Design Principle**: Model IDs are **environment-overridable** — no code change needed on retirement.

### 1.2 Quota & Budget Enforcement
- **Org-level daily quota** via Redis (`GROQ_DAILY_REQUEST_LIMIT`, default 100 → raised to 300)
- **Per-call time budget** (`TOTAL_BUDGET_SECONDS`, default 100s, clamped to [60, 3600])
- **Quota counted logically**: `generate_best(n=3)` consumes **1 quota slot**, not n (the logical layer counts 1 request, executes 3 parallel calls)
- **Fail-open design**: Redis outage → requests allowed (never break AI features)

### 1.3 Model Retirement Resilience
- All model IDs configurable via environment variables
- Retirement never requires code changes — just update env config
- Canary probe command detects failures before users are affected

---

## 2. `generate_best()` — Best-of-N Generator

### 2.1 Architecture
```python
def generate_best(system_prompt, user_prompt, *, n=3, judge=True,
                  temperature=0.7, max_tokens=4096) -> dict:
```

### 2.2 Execution Flow
1. **Parallel Candidate Generation**: Using `concurrent.futures.ThreadPoolExecutor`, generate n candidates concurrently
   - Each call reuses `_call_groq`'s retry/fallback logic
   - Per-call timeout = remaining budget // n (never exceeds 100s ceiling)
   - Quota: 1 logical slot consumed regardless of n

2. **Validation**: Each candidate is validated:
   - JSON parseability (if expected)
   - Bounds checks on generated values
   - Cross-check against injected deterministic facts (similarity %, AI-risk band, match IDs)

3. **Judge Evaluation** (if `judge=True`):
   - One `gpt-oss-120b` call picks the best candidate by rubric
   - Rubric: correctness vs injected deterministic facts, clarity, specificity
   - **Crucial**: Judge cannot invent numbers — validator cross-checks any number in output against injected facts
   - Candidates contradicting injected facts are automatically rejected

4. **Fallback**: If all n candidates fail validation → return `{"success": False, ...}` → callers use template fallback

### 2.3 Latency & Cost
- **Parallel targets**: ~15–25s total (9B model is fast)
- **Judge adds**: ~5–10s
- **Total well under 100s budget**
- **Cost**: ~3× tokens per narrative generation
  - Daily request limit raised from 100 → 300 (still far below Groq's 1,000/day free cap)

---

## 3. Canary Probe — `check_llm_chain`

### 3.1 Purpose
Daily health check that pings each model in the chain with a trivial known-good prompt.

### 3.2 Report
- Pass/fail per model
- Scheduled via Celery beat or Windows task (daily)
- Failure → `logger.warning` + optional email/console alert
- Catches model retirement before users hit it (the failure mode that silently killed 4 features last time)

### 3.3 Implementation
```python
# Management command: check_llm_chain
def handle(self, *args, **options):
    models = [
        os.environ.get("GROQ_MODEL", DEFAULT_GROQ_MODEL),
        os.environ.get("GROQ_MODEL_FALLBACK", DEFAULT_GROQ_MODEL_FALLBACK),
        os.environ.get("GROQ_MODEL_TERTIARY", DEFAULT_GROQ_MODEL_TERTIARY),
    ]
    for model in models:
        result = call_groq_with_known_good_prompt(model)
        report(model, result.success)
```

---

## 4. Eval-and-Promote Harness — "Auto-Upgrading" System

### 4.1 Golden Set (`backend/ml/golden_set/`)
~100 fixture documents with labels:

| Label | Description | Expected Verdict Band | Expected Exclusions |
|-------|-------------|----------------------|---------------------|
| `human` | Student-written essays | `ready` | None |
| `ai_generated` | Pure AI output | `not_ready` | None |
| `hybrid` | Mixed human/AI | `fix` | Low similarity |
| `properly_cited` | AI with proper citations | `ready` | Missing citations |
| `plagiarized` | Direct copying | `not_ready` | None |
| `boilerplate_heavy` | High overlap with sources | `fix` | Quote/exclusion handling |
| `efl_writing` | English as Foreign Language | `fix` | EFL false positives ≤ 5% |

Each fixture carries:
- Expected verdict band (`ready`/`fix`/`not_ready`)
- Expected exclusions (match IDs that should be excluded, e.g., quoted material)
- Ground-truth AI-risk band

### 4.2 Evaluation (`backend/ml/evaluation.py`)
Metrics tracked:

| Metric | Target |
|--------|--------|
| Verdict band accuracy (ready/fix/not_ready) | ≥ 90% |
| False-accusation rate on cited/human fixtures | 0% (hard gate) |
| EFL false-positive rate | ≤ 5% |
| JSON validity of LLM outputs | 100% |
| Determinism: same input, 2 runs → identical scores | 100% |

### 4.3 Promotion Flow (`manage.py promote_llm`)
1. **Evaluate candidate** (model ID, prompt version, or threshold value) against golden set
2. **Beats current on every metric** → write to config (env-style override file or DB setting), log promotion with scores
3. **Mixed/regressed** → reject, keep current
4. **Auto-rollback trigger**: If production error rate on LLM features spikes (or canary fails) within 24h of promotion → revert to previous config + alert
5. **Auto-run**: Nightly via Celery beat; eager dev fallback runs inline

### 4.4 JSON Validity & Determinism Guarantees
- **100% JSON validity**: All LLM outputs validated against strict schema before scoring
- **100% determinism**: Same input, 2 runs → identical scores (controlled temperature, seeded prompts)
- **Verdict bands computed deterministically**: Pure code, no LLM involvement in verdict logic
- **Narrative text is the only LLM-varying part**, excluded from any hashing/comparison guarantees

---

## 5. Readiness Verdict Engine

### 5.1 Checks & Bands
```json
{
  "similarity": {
    "score": 12,
    "band": "low",
    "excluded": ["quote", "reference"],
    "deterministic": true,
    "explanation": "..."
  },
  "ai_risk": {
    "band": "low|medium|high",
    "explanation": "...",
    "flagged_sentences": [{"text": "...", "why": "..."}]
  },
  "citations": {
    "complete": false,
    "missing": [...]
  },
  "standards": {
    "issues": [...]
  },
  "grammar": {
    "score": 88,
    "issue_count": 4
  }
}
```

### 5.2 Verdict Rules (Deterministic Code)
| Condition | Verdict |
|-----------|---------|
| Plagiarism-grade similarity uncorrected | `not_ready` |
| Missing required sections | `not_ready` |
| Any high-severity issue (uncited match, AI-risk high with flagged sentences, missing citations) | `fix` |
| All checks pass bands | `ready` |

### 5.3 Frontend Component
- `ReadinessReport` on scan-results page
- Verdict banner first, expandable evidence
- Each fix as action button (wires Phase 2)
- LLM narrative generated by `generate_best()`; null → template text

---

## 6. Fix Loop — Interactive Remediation

### 6.1 Fix Actions
Each `fixes[]` item provides action buttons:
- **Cite** → citation generator prefilled from match source
- **Paraphrase** → paraphraser with match text preloaded
- **Quote** → inserts quoted+attributed form

### 6.2 Auto-Re-scan
- After applying any fix → auto re-scan (reuse existing scan endpoint)
- Readiness recomputed → progress bar converges to ✅ READY
- **Guard**: Max 10 auto-rescans per scan, then manual scan button required

### 6.3 Resolution Endpoint
POST `/api/plagiarism/readiness/<scan_id>/resolve/`
- Records fix → rechecks chain server-side so loop state survives refresh

---

## 7. Proof Pack — Deterministic Documentation

### 7.1 Integration
- Wire existing Defense Assistant (`defense_views.py`) into readiness report as "Proof" section
- Export single PDF containing:
  - Readiness verdict
  - Scan receipts (source list, timestamps, scores)
  - Defense document

### 7.2 Deterministic Receipt Hash
```
sha256(scan_id + scores + timestamp)
```
- Document is verifiable later (hash can be recomputed)
- Ensures document integrity and non-repudiation

---

## 8. Ephemeral / Privacy Mode

### 8.1 User Toggle
"Don't store my document" → scan runs with `original_text` never persisted

### 8.2 Implementation
- **Backend**: Small change in `scan_service.py` + nullable/short-lived storage path
- **Retention job**: Purges text within minutes when enabled
- **Marketing line**: "We never keep your paper" — addresses #1 Reddit fear (currently stores up to 500k chars)

### 8.3 Storage Path
- When enabled: store only scores/metadata, or hash-only row
- `original_text` field becomes nullable with short retention
- Purge job runs every 15 min or via cron

---

## 9. Privacy & Data Governance

### 9.1 Core Principles
1. **User owns their text** — ephemeral mode optional
2. **Deterministic scores** — no hidden LLM variability in verdicts
3. **Zero false accusations** on properly-cited/human fixtures (hard gate)
4. **EFL false-positives ≤ 5%** — monitored and bounded
5. **Transparent** — users can opt-out of storage entirely

### 9.2 Data Retention
- Default: full text stored (current behavior)
- Ephemeral mode: text purged within minutes
- All storage logged and auditable

---

## 10. Testing & Verification Plan

### 10.1 Backend Tests
- `pytest` for verdict rules (all band transitions)
- `generate_best` tests (mocked Groq: parallelism, quota=1, budget clamp, judge rejection of number-contradicting candidates, template fallback)
- Eval harness metrics verification
- Promotion/rollback logic tests
- Target: all 681 existing + new tests green

### 10.2 Frontend Tests
- `vitest` for readiness component state transitions
- `npm run build` green

### 10.3 Live Verification
- Canary command run manually
- Golden-set eval run once for baseline score

### 10.4 Non-Negotiables Preserved
- PostgreSQL dev DB
- No `.env` secrets printed
- Uncommitted files untouched (`defense_assistant.py`, `citation_graph.py`, `test_isolated.py`, etc.)
- Deterministic scores everywhere

---

## 11. Risks & Mitigations

| Risk | Mitigation |
|------|-----------|
| `qwen3.5-9b` ID differs on Groq (naming, e.g. `qwen/qwen3.5-9b`) | Verify against GET `/v1/models` at implementation time; ID is env-configurable, no code change needed if it differs |
| Best-of-3 triples token burn | Quota counted per logical request; default raised to 300/day; Groq free cap 1,000/day |
| Judge introduces nondeterminism | Numbers validated against injected facts; verdict itself computed deterministically; narrative excluded from score guarantees |
| Auto-promotion flips a bad model at 2am | Hard gates (0% false-accusation), auto-rollback within 24h, promotion log |
| Eager Celery in dev runs nightly eval inline | Fine for dev; production uses beat when Redis is up |

---

## 12. Summary of Files to Create/Modify

### Create:
- `backend/ml/golden_set/` — ~100 fixture documents with labels and expected verdicts
- `backend/ml/evaluation.py` — Metrics computation and golden-set evaluation
- `backend/plagiarism/readiness.py` — Readiness verdict engine
- `backend/manage.py` — `evaluate_llm` and `promote_llm` management commands
- `backend/services/groq_service.py` — `generate_best()`, `DEFAULT_GROQ_MODEL_TERTIARY`, `check_llm_chain`

### Modify:
- `backend/services/groq_service.py` — Add tertiary model, `generate_best()`, canary probe
- `backend/plagiarism/urls.py` — Add readiness endpoints
- `backend/plagiarism/views.py` — Add readiness API views
- `backend/plagiarism/models.py` — Add readiness fields to `PlagiarismScan` (if needed)
- Frontend: `ReadinessReport` component, fix action buttons

---

## 13. Philosophy
> "Any sufficiently advanced LLM integration is indistinguishable from a reliable engineering system."

This plan moves AcademiaAI from "LLM features that sometimes work" to "a deterministic, evaluable, promotable LLM pipeline" — where every promotion is data-driven, every rollback is automatic, and every user has full control over their data.
