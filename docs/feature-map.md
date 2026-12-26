# AcademiaAI — Feature Map

Version 1.0 · Phase 0 deliverable · Derived from `docs/api-contract.md` (backend source) and the master plan product map.

Rule: anything not backed by a real endpoint is **not built**. Endpoint names below are the exact ones from the contract.

---

## Route inventory

| # | Route | Purpose | Endpoint(s) | Sync/Async | Backed by real data | Notes |
|---|---|---|---|---|---|---|
| 1 | `/` | Landing film and entry | None | — | Yes (static) | All sample content labelled "Demo" |
| 2 | `/login` | Sign in | `POST /api/auth/login/` | sync | Yes | 401 invalid, 423 locked |
| 3 | `/register` | Create account | `POST /api/auth/register/` | sync | Yes | Sets cookies, sends verification email |
| 4 | `/verify-email` | Confirm email | `POST /api/auth/verify-email/`, `POST /api/auth/send-verification/` | sync | Yes | Token from email link `{FRONTEND_URL}/verify-email/{token}` |
| 5 | `/forgot-password` | Request reset code | `POST /api/auth/send-reset/` | sync | Yes | Always same confirmation (privacy) |
| 6 | `/reset-password` | Set new password | `POST /api/auth/verify-reset-code/`, `POST /api/auth/complete-reset/` | sync | Yes | 6-digit code, 15 min, 5 attempts |
| 7 | `/dashboard` | Overview and recent work | `GET /api/auth/stats/`, `GET /api/plagiarism/history/` | sync | Yes | Only numbers the API returns |
| 8 | `/plagiarism` | Upload and scan | `POST /api/plagiarism/check/`, `GET /api/plagiarism/status/<id>/`, `GET /api/plagiarism/report/<id>/`, `GET /api/plagiarism/report/<id>/download/` | **async (poll)** | Yes | 202 → poll → terminal; PDF download |
| 9 | `/ai-detection` | Detect AI-written text | `POST /api/plagiarism/ai-detect/` | sync | Yes | ≥20 words; paragraph + sentence scores |
| 10 | `/humanizer` | Rewrite for natural tone | `POST /plagiarism/humanize/` → `POST /api/plagiarism/humanize/` | sync | Yes | modes: standard/aggressive/academic; no history persisted |
| 11 | `/paraphraser` | Rephrase passages | `POST /api/plagiarism/paraphrase/` | sync | Yes | 10 modes + synonym_level + freeze_words; history via `GET /api/plagiarism/rewrite-history/` |
| 12 | `/grammar` | Grammar corrections | `POST /api/plagiarism/grammar/`, `GET /api/plagiarism/grammar-checks/` | sync | Yes | 5 modes; issues with positions; accept/dismiss |
| 13 | `/format-check` | Structural validation | `POST /api/documents/check-format/` | sync | Yes | 9 standards; issues with line + suggestion |
| 14 | `/citations` | Reference management | `GET /api/documents/citations/`, `POST /api/documents/citations/create/`, `POST /api/documents/citations/verify/` | sync | Yes | doi or title required; CrossRef verify |
| 15 | `/research` | Search sources | `GET /api/documents/citations/search/` | sync | Yes | crossref / openalex / semantic_scholar |
| 16 | `/writing` | Writing analysis | `POST /api/writing/analyze/` | sync | Yes | ≥50 chars; readability + issues + suggestions |
| 17 | `/compare` | Compare two documents | `POST /api/writing/compare/` | sync | Yes | ≥20 chars each; similarity metrics + verdict |
| 18 | `/scan-history` | Past scans | `GET /api/plagiarism/history/`, `GET /api/plagiarism/<pk>/` | sync | Yes | Paginated; client-side sort/filter |
| 19 | `*` | Not found | None | — | Yes (static) | "This page is blank." |

---

## Supporting routes (secondary)

| Route | Purpose | Endpoint(s) | Backed |
|---|---|---|---|
| `/profile` (in account menu) | View/edit profile | `GET/PATCH /api/auth/profile/` | Yes |
| change password (dialog or page) | Change password | `POST /api/auth/change-password/` | Yes |
| rewrite history (inside paraphraser/grammar tabs) | Past rewrites | `GET /api/plagiarism/rewrite-history/`, `GET /api/plagiarism/grammar-checks/` | Yes |
| `/__kit` (dev only) | Component gallery | None | Yes (dev route, excluded from prod build) |

---

## Not built (no backend support)

| Feature | Reason |
|---|---|
| Folders / research collections | No backend support (plan out of scope) |
| Payment / billing / subscription screens | No backend endpoints |
| Sharing scans with other users | No share endpoint |
| Re-run a scan from history | No re-run endpoint (submit again via `/plagiarism`) |
| Export citations to BibTeX/RIS | No export endpoint in contract (only formatted_citation field) |
| Document editor with autosave | Documents API exists but no autosave/patch-content flow designed; documents CRUD is available but not a route in the product map |
| OAuth / Google login | No backend endpoint |
| Two-factor authentication | No backend endpoint |
| WebSocket live status | No channels; polling only |
| LTI launch UI | Backend endpoints exist (`/api/lti/*`) but LMS-side flow, not a user-facing page |

---

## Async flows

| Flow | Submit | Poll | Terminal states |
|---|---|---|---|
| Plagiarism scan | `POST /api/plagiarism/check/` → 202 `{scan_id}` | `GET /api/plagiarism/status/<id>/` at 1.5s → backoff to 5s after 20s; stop at 5 min | `completed`, `degraded`, `failed` |

All other endpoints are synchronous.

---

## Route → checklist status

Every route must pass Appendix A of the master plan before marked done. Build order per plan Section 13:

- Phase 1: foundation (tokens, primitives, `/__kit`, test harness)
- Phase 2: auth + shell (login, register, verify, forgot, reset, 404, app shell)
- Phase 3: humanizer
- Phase 4: plagiarism upload + polling + AI detection
- Phase 5: remaining tools (paraphraser, grammar, format, citations, research, writing, compare, dashboard, scan history)
- Phase 6: landing film
- Phase 7: hardening
