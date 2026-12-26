# AcademiaAI — API Contract

Version 1.0 · Derived from backend source · Phase 0 deliverable

Base URL prefix: `/api/`. API style: DRF class-based views (no ViewSets/Routers).
OpenAPI docs: `GET /api/schema/`, `GET /api/docs/` (Swagger), `GET /api/redoc/`.

---

## 1. Authentication

**JWT (SimpleJWT) with dual delivery: httpOnly cookies + `Authorization: Bearer` header.**

| Aspect | Value |
|---|---|
| Access token lifetime | 15 minutes (HS256) |
| Refresh token lifetime | 7 days |
| Refresh rotation | On; blacklist after rotation |
| Header auth | `Authorization: Bearer <access_token>` |
| Cookie auth | `access_token` (httpOnly, SameSite=Lax, max-age 900s, path `/`), `refresh_token` (httpOnly, max-age 7d, path `/api/auth/token/refresh/`) |
| Resolution order | cookie `access_token` → fallback to Authorization header |
| Custom claims | `user_id`, `email`, `role`, `username` |
| Login identifier | **email** |
| CSRF | API is token-based; `CORS_ALLOW_CREDENTIALS=True` |

**Cookie refresh flow:** `POST /api/auth/token/refresh/` reads `refresh_token` cookie, injects into body if absent, returns `{access, refresh}` and re-sets both cookies.

## 2. Global conventions

### Error envelope (DRF-raised exceptions)
```json
{ "error": true, "status_code": 401, "message": "…", "request_id": "ab12cd34", "details": { … } }
```
> **Exception:** manual `Response(...)` payloads (login failures, lockout, business errors) are raw without this envelope. Clients must handle both shapes.

### Pagination
`StandardResultsPagination`: `page_size=20` (query param `page_size`, max 100) → `{count, next, previous, results}`.

### Throttling
| Scope | Rate | Applied to |
|---|---|---|
| anon | 30/min | all anonymous |
| user | 60/min | all authenticated |
| auth | 10/min | `POST /api/auth/login/` |
| burst | 3/min | `POST /api/auth/register/` |
| plagiarism_check | 10/hour | `POST /api/plagiarism/check/` |
| paraphrase | 20/hour | `POST /api/plagiarism/paraphrase/`, `/humanize/` |
| grammar_check | 30/hour | `POST /api/plagiarism/grammar/` |

Throttled → **429** (wrapped in error envelope).

### Request limits
- Body > 20 MB → `413 {"error": "Request body too large. Maximum size is 20MB."}`
- Every response carries `X-Request-ID`, `X-Response-Time`.

### Standard status codes
`401` no/invalid token · `403` email-verification / quota · `400` validation · `404` not found/not owned · `405` wrong method · `429` throttle · `500` unexpected.

---

## 3. System / Core

### GET `/api/health/` — AllowAny
**200:** `{status: "ok|degraded", checks: {database, redis, disk: {free_gb, total_gb, percent_free, status}}}`

### GET `/api/metrics/` — IsAuthenticated
**200:** `{total_scans, scans_last_30_days, active_users_30_days, avg_scan_time_ms, error_rate_percent, period: "30_days"}`

### POST `/api/writing/analyze/` — IsAuthenticated
**Request:** `{text: string}` (required, ≥50 chars)
**200:** `{readability_score, grade_level, flesch_kincaid, coleman_liau, automated_readability, word_count, sentence_count, paragraph_count, avg_words_per_sentence, avg_chars_per_word, passive_voice_pct, adverb_density, vocabulary_richness, sentence_variety, transition_density, issues: [{type, severity, message}], suggestions: [string]}`
**400:** `{"error": "Text is required"}` / `"Text too short for analysis (min 50 characters)"`

### POST `/api/writing/compare/` — IsAuthenticated
**Request:** `{text1: string, text2: string}` (both ≥20 chars)
**200:** `{overall_similarity, word_overlap, phrase_overlap, structural_similarity, common_words, unique_to_text1, unique_to_text2, common_phrases, text1_words, text2_words, verdict}`
**400:** missing/short

---

## 4. Authentication & Accounts — `/api/auth/`

### POST `/api/auth/register/` — AllowAny, throttle burst (3/min)
**Request:**
| Field | Type | Required | Notes |
|---|---|---|---|
| email | string (email) | yes | unique |
| username | string | yes | |
| password | string | yes | min 8 chars |
| password_confirm | string | yes | must match password |
| university | string | no | default "" |
| role | string | no | default "student" |

**201:** `{user: UserSerializer, tokens: {refresh, access}, message}` + sets cookies. Sends verification email.
**400:** field errors (raw `serializer.errors`).

### POST `/api/auth/login/` — AllowAny, throttle auth (10/min)
**Request:** `{email, password}`
**200:** `{access, refresh}` + both cookies set.
**401:** `{"error": true, "message": "Invalid credentials. N attempt(s) remaining before lockout."}`
**423 Locked:** `{"error": true, "message": "Account locked…", "locked_out": true, "retry_after_seconds": int}`
**Lockout:** 5 failed attempts → 30-minute lockout.

### POST `/api/auth/token/refresh/` — AllowAny
**Request:** `{refresh?: string}` — optional if `refresh_token` cookie present.
**200:** `{access, refresh}` (rotated) + cookies re-set. **401** invalid/expired.

### POST `/api/auth/logout/` — IsAuthenticated
**Request:** `{refresh?: string}` (optional)
**200:** `{"message": "Logged out successfully"}` — blacklists refresh token, deletes cookies.

### GET|PATCH `/api/auth/profile/` — IsAuthenticated
**Response / PATCH body (UserSerializer):**
| Field | Type | Writable? |
|---|---|---|
| id | int | ro |
| email | string | yes |
| username | string | yes |
| university | string | yes |
| role | string (`student\|researcher\|advisor`) | yes |
| is_premium | bool | ro |
| storage_used | int | ro |
| storage_used_mb | float | ro |
| storage_limit | int | **writable** |
| storage_limit_mb | float | ro |
| scans_this_month | int | ro |
| scans_limit | int | **writable** |
| can_scan | bool | ro |
| email_verified | bool | ro |

### POST `/api/auth/change-password/` — IsAuthenticated
**Request:** `{old_password, new_password}`
**200:** `{"message": "Password changed successfully. Please log in again."}`
**400:** `{"error": "…"}` variants (missing fields, wrong current password, <8 chars, same password)

### GET `/api/auth/stats/` — IsAuthenticated
**200:** `{total_scans, total_rewrites, total_grammar_checks, total_documents, scans_this_month, scans_limit, storage_used_mb, storage_limit_mb, is_premium, email_verified}`

### Email verification
| Endpoint | Auth | Request | Success | Errors |
|---|---|---|---|---|
| POST `/api/auth/send-verification/` | AllowAny | `{email}` | 200 `{"message": "…"}` (always generic) | 400 `{"error": "Email is required"}` |
| POST `/api/auth/verify-email/` | AllowAny | `{token}` | 200 `{"message": "Email verified successfully"}` | 400 `{"error": "Invalid or expired verification token"}` |

Verification link emailed: `{FRONTEND_URL}/verify-email/{token}`

### Password reset (6-digit code, 15 min, max 5 attempts, single-use)
| Endpoint | Auth | Request | Success | Errors |
|---|---|---|---|---|
| POST `/api/auth/send-reset/` | AllowAny | `{email}` | 200 `{success: true, message}` (generic if user missing) | 400 missing email; 500 send failure |
| POST `/api/auth/verify-reset-code/` | AllowAny | `{email, token}` | 200 `{success: true, message, email}` | 400 invalid; 404 user not found; 403 too many attempts / expired / used |
| POST `/api/auth/complete-reset/` | AllowAny | `{email, token, new_password}` | 200 `{success: true, message}` | 400 missing / <8 chars; 404; 403 attempts / invalid |

---

## 5. Plagiarism — `/api/plagiarism/`

### POST `/api/plagiarism/check/` — ASYNC (Celery) · IsAuthenticated + IsEmailVerified · throttle 10/hour
**Request (JSON or multipart):**
| Field | Type | Required | Notes |
|---|---|---|---|
| text | string | one of text/file | ≤ 500,000 chars |
| file | file | one of text/file | PDF/DOCX/DOC/TXT; ≤ 20 MB; MIME sniffed |
| document_name | string | no | default "Untitled Document" |

**202:** `{"scan_id": int, "status": "pending", "message": "Scan submitted for processing"}`
**400** no text / too long / extraction failed · **403** monthly limit or unverified email · **413** file too large · **415** file type not allowed · **429** · **500**

### GET `/api/plagiarism/status/<scan_id>/` — POLLING · IsAuthenticated (owner-scoped → 404 otherwise)
**200:**
```json
{ "id": int, "status": "pending|processing|completed|degraded|failed",
  "document_name": string, "overall_score": float, "ai_generated_score": float,
  "word_count": int, "sentence_count": int, "sources_searched": int,
  "scan_duration_ms": int, "scanned_at": datetime, "matches_count": int,
  "matches": [{ "id", "matched_text", "source_url", "source_title", "source_snippet",
                "similarity_score", "match_type": "exact|paraphrased|structural|partial|ai",
                "position_start", "position_end", "confidence", "engine" }],
  "ai_result": { "overall_score", "confidence", "model_version" } | null,
  "error": null | string }
```
`matches`/`ai_result` populated only when status ∈ {completed, degraded}; `error` non-null only for degraded. Always 200 for an owned scan.

### GET `/api/plagiarism/history/` — IsAuthenticated · paginated, ordered -scanned_at
**200:** paginated `{count, next, previous, results: [...]}` where each item = scan fields (except `original_text`) + `matches[]`, `scan_id`, `created_at`, `matches_count`.

### GET `/api/plagiarism/<pk>/` — IsAuthenticated · owner-scoped
**200:** same shape as list item (no pagination).

### POST `/api/plagiarism/paraphrase/` — IsAuthenticated + IsEmailVerified · throttle 20/hour · SYNC
**Request:**
| Field | Type | Constraints |
|---|---|---|
| text | string | required, 10–50,000 chars |
| mode | enum | `standard, fluency, formal, academic, simplify, creative, expand, shorten, humanize, custom` (default `standard`) |
| synonym_level | float | 0.0–1.0, default 0.5 |
| freeze_words | string[] | default [] |
| custom_instruction | string | default "" (mode=`custom`) |

**200:** `{id, output, original_word_count, rewritten_word_count, change_percentage, mode, duration_ms}` (persists RewriteHistory)
**400 / 403 / 429 / 500**

### POST `/api/plagiarism/grammar/` — IsAuthenticated + IsEmailVerified · throttle 30/hour · SYNC
**Request:** `{text: string (10–50,000), mode: "basic"|"standard"|"academic"|"esl"|"strict" (default "standard")}`
**200:** `{id, output, corrected_text, issues: [{type: "grammar|spelling|punctuation|style|clarity", original, suggestion, explanation, severity: "low|medium|high", position_start, position_end}], score: float (0–100), issue_count, mode, duration_ms}` (persists GrammarCheck)
**400 / 403 / 429 / 500**

### GET `/api/plagiarism/rewrite-history/` — IsAuthenticated · paginated, max 50 rows
**200:** paginated results: `{id, user, original_text, rewritten_text, mode, original_word_count, rewritten_word_count, change_percentage, duration_ms, created_at}`

### GET `/api/plagiarism/grammar-checks/` — IsAuthenticated · paginated, max 50 rows
**200:** paginated results: `{id, user, text, corrected_text, issues[], score, mode, issue_count, duration_ms, created_at}`

### POST `/api/plagiarism/humanize/` — IsAuthenticated + IsEmailVerified · throttle 20/hour · SYNC
**Request:** `{text: string (10–50,000), mode: "standard"|"aggressive"|"academic" (default "standard")}`
**200:** `{output, original_word_count, humanized_word_count, mode, duration_ms}` — no history persisted.
**400 / 403 / 429 / 500**

### POST `/api/plagiarism/ai-detect/` — IsAuthenticated + IsEmailVerified · SYNC
**Request:** `{text: string}` — must be ≥ 20 words.
**200:**
```json
{ "overall_score": float, "confidence": float, "is_ai": bool,
  "verdict": "AI-Generated" | "Human-Written",
  "paragraph_scores": [{ "text"(≤200), "score", "word_count" }],
  "sentence_scores": [{ "text"(≤100), "score" }],
  "metrics": { word_count, sentence_count, vocab_richness, avg_word_length, avg_sentence_length,
               sentence_length_variance, burstiness, transition_entropy, punctuation_ratio,
               ai_phrase_count, ai_phrase_density, type_token_ratio, hapax_legomena_ratio,
               yule_k_measure, avg_sentence_complexity, passive_voice_ratio, repeated_starters,
               formality_score, connective_density, paragraph_uniformity, vocabulary_diversity,
               sentence_rhythm, redundancy_score } }
```
**400:** `{"error": "Text must be at least 20 words for reliable AI detection"}`

### GET `/api/plagiarism/report/<scan_id>/` — IsAuthenticated · owner-scoped
**200:**
```json
{ "scan": { id, document_name, status, scanned_at, scan_duration_seconds, word_count, sentence_count, sources_searched },
  "scores": { "plagiarism": float, "ai_generated": float, "risk_level": "low|moderate|high" },
  "summary": { "total_matches": int, "match_types": {…}, "average_similarity": float },
  "ai_detection": { overall_score, confidence, model_version } | null,
  "matches": [{ id, matched_text(≤500), source_url, source_title, similarity_score, match_type, engine, confidence, position_start, position_end }] }
```
**400:** report only for completed scans · **404** not found

### GET `/api/plagiarism/report/<scan_id>/download/` — IsAuthenticated · owner-scoped
**200:** binary `application/pdf`, `Content-Disposition: attachment`
**400** not completed · **404** · **500** generation failed

---

## 6. Documents — `/api/documents/`

### GET|POST `/api/documents/` — IsAuthenticated · paginated
**GET 200:** paginated Document list (user-scoped, -updated_at).
**POST request:** `title` (≤255, required), `doc_type` (`report|thesis|proposal|paper|essay|dissertation`, required), `format_standard` (`ieee|apa|mla|chicago|harvard|vancouver|nature|elsevier|springer`, default `ieee`), `content` (JSON object, required), `status` (default `"draft"`).
Read-only: `id, user, word_count, created_at, updated_at`.
**201** created · **400** validation

### GET|PUT|PATCH|DELETE `/api/documents/<pk>/` — IsAuthenticated · owner-scoped → 404
**200** Document · **204** DELETE · **400** · **401**

### POST `/api/documents/check-format/` — IsAuthenticated
**Request:**
| Field | Type | Notes |
|---|---|---|
| document_id | int | optional; loads owner's document |
| text | string | optional; required if no document_id |
| standards | string[] or comma-string | |
| standard | string | single-standard shorthand |

Supported: `ieee, apa, mla, chicago, harvard, vancouver, nature, elsevier, springer`.
**200:** `{"results": [{standard, compliant: bool (score ≥ 80), score, issues: [{type: "title|abstract|structure|references|citation|formatting|paragraph", line, message, suggestion}]}]}`
**400** missing standard/text · **404** document not found

### POST `/api/documents/generate/` — IsAuthenticated
**Request:** `title` (required), `doc_type` (required), `format_standard`, `topic` (required), `keywords: string[]`, `references: string[]`
**201:** full Document payload — `content = {title, sections: [{number, title, content}], keywords, references, abstract, text}`
**400** validation

---

## 7. Citations — `/api/documents/citations/`

### GET `/api/documents/citations/` — IsAuthenticated · paginated
**Query params:** `style`, `document_id`, `page`, `page_size`
**200:** paginated Citation list. Fields: `id, user, document, doi, title, authors: string[], year, journal, volume, issue, pages, url, publisher, citation_style ("apa|mla|chicago|harvard|ieee|vancouver"), formatted_citation, verified, created_at`.

### POST `/api/documents/citations/create/` — IsAuthenticated
**Request:** `title` (≤500), `authors: string[]`, `year, journal, volume, issue, pages, doi, url, publisher` (optional), `citation_style` (default `apa`), `document_id: int|null`. **Either `doi` or `title` required.**
If doi given without title, metadata auto-fetched from CrossRef.
**201:** full Citation · **400** missing doi/title

### POST `/api/documents/citations/verify/` — IsAuthenticated
**Request:** `{doi: string}` (required)
**200:** `{verified: bool, mismatches: [...], crossref_data: {doi, title, authors, year, journal, volume, issue, pages, publisher, url, type, verified}}` or `{verified: false, error: "DOI not found"}`
**400:** doi required

### GET `/api/documents/citations/search/` — IsAuthenticated (research paper search)
**Query params:** `q` (required), `source: "crossref"|"openalex"|"semantic_scholar"` (default crossref)
**200:** `{results: [...], source, count}`
- crossref item: `{doi, title, authors, year, journal, url}` (max 5)
- openalex item: `{id, title, abstract, authors, year, journal, doi, url, citation_count, type}`
- semantic_scholar item: `{url, title, source_snippet, year, authors, citation_count}`
**400:** query required / invalid source

---

## 8. LTI 1.3 — `/api/lti/` (AllowAny, no auth classes)

### POST `/api/lti/launch/`
**Request:** `state, id_token, client_id, deployment_id` (all required)
**Success:** 302 redirect to `{redirect_url}?lti_user={user_id}&state={state}`
**400** missing params · **403** unknown deployment / validation failed

### POST `/api/lti/callback/`
**Request:** `deployment_id, user_id, lineitem_id, score` (required), `comment`, `resource_link_id` (optional); score ∈ [0.0, 1.0]
**202:** `{id, status: "pending", score_payload: {...}, lineitem_id, user_id}`
**400** missing/invalid score · **403** unknown deployment · **404** user not found

---

## 9. Async architecture

No websockets. Async work uses **Celery + polling**.

### Scan pipeline (only user-facing async flow)
1. `POST /api/plagiarism/check/` → **202** with `scan_id`, row `status="pending"`.
2. Celery task dispatched → `status="processing"` → runs plagiarism engine + AI detector.
3. Final status: `completed` (both OK) · `degraded` (plagiarism failed, AI OK; scores partial) · `failed` (both failed).
4. Client polls `GET /api/plagiarism/status/<scan_id>/` until terminal.

---

## 10. Endpoint summary

| # | Method | Path | Auth | Throttle | Sync/Async |
|---|---|---|---|---|---|
| 1 | GET | `/api/health/` | AllowAny | anon | sync |
| 2 | GET | `/api/metrics/` | IsAuthenticated | user | sync |
| 3 | POST | `/api/writing/analyze/` | IsAuthenticated | user | sync |
| 4 | POST | `/api/writing/compare/` | IsAuthenticated | user | sync |
| 5 | POST | `/api/auth/register/` | AllowAny | burst 3/min | sync |
| 6 | POST | `/api/auth/login/` | AllowAny | auth 10/min | sync |
| 7 | POST | `/api/auth/token/refresh/` | AllowAny | — | sync |
| 8 | POST | `/api/auth/logout/` | IsAuthenticated | user | sync |
| 9 | GET/PATCH | `/api/auth/profile/` | IsAuthenticated | user | sync |
| 10 | POST | `/api/auth/change-password/` | IsAuthenticated | user | sync |
| 11 | GET | `/api/auth/stats/` | IsAuthenticated | user | sync |
| 12 | POST | `/api/auth/send-verification/` | AllowAny | anon | sync |
| 13 | POST | `/api/auth/verify-email/` | AllowAny | anon | sync |
| 14 | POST | `/api/auth/send-reset/` | AllowAny | anon | sync |
| 15 | POST | `/api/auth/verify-reset-code/` | AllowAny | anon | sync |
| 16 | POST | `/api/auth/complete-reset/` | AllowAny | anon | sync |
| 17 | POST | `/api/plagiarism/check/` | IsAuth + EmailVerified | 10/hr | **async** |
| 18 | GET | `/api/plagiarism/status/<id>/` | IsAuthenticated | user | poll |
| 19 | GET | `/api/plagiarism/history/` | IsAuthenticated | user | sync |
| 20 | GET | `/api/plagiarism/<pk>/` | IsAuthenticated | user | sync |
| 21 | POST | `/api/plagiarism/paraphrase/` | IsAuth + EmailVerified | 20/hr | sync |
| 22 | POST | `/api/plagiarism/grammar/` | IsAuth + EmailVerified | 30/hr | sync |
| 23 | GET | `/api/plagiarism/rewrite-history/` | IsAuthenticated | user | sync |
| 24 | GET | `/api/plagiarism/grammar-checks/` | IsAuthenticated | user | sync |
| 25 | POST | `/api/plagiarism/humanize/` | IsAuth + EmailVerified | 20/hr | sync |
| 26 | POST | `/api/plagiarism/ai-detect/` | IsAuth + EmailVerified | user | sync |
| 27 | GET | `/api/plagiarism/report/<id>/` | IsAuthenticated | user | sync |
| 28 | GET | `/api/plagiarism/report/<id>/download/` | IsAuthenticated | user | sync |
| 29 | GET/POST | `/api/documents/` | IsAuthenticated | user | sync |
| 30 | GET/PUT/PATCH/DELETE | `/api/documents/<pk>/` | IsAuthenticated (owner) | user | sync |
| 31 | POST | `/api/documents/check-format/` | IsAuthenticated | user | sync |
| 32 | POST | `/api/documents/generate/` | IsAuthenticated | user | sync |
| 33 | GET | `/api/documents/citations/` | IsAuthenticated | user | sync |
| 34 | POST | `/api/documents/citations/create/` | IsAuthenticated | user | sync |
| 35 | POST | `/api/documents/citations/verify/` | IsAuthenticated | user | sync |
| 36 | GET | `/api/documents/citations/search/` | IsAuthenticated | user | sync |
| 37 | POST | `/api/lti/launch/` | none | anon | 302 |
| 38 | POST | `/api/lti/callback/` | none | anon | 202 |

---

## 11. Contract caveats

1. Manual `Response()` error payloads bypass the global error envelope — handle both `{error, message}` and `{error, status_code, message, request_id, details}`.
2. `storage_limit` and `scans_limit` are client-writable on `PATCH /api/auth/profile/`.
3. `POST /api/plagiarism/humanize/` does not persist history (no listing endpoint).
4. Two refresh endpoints exist: cookie-aware `/token/refresh/` and legacy `/token/refresh/header/`.
5. `IsOwner`, `IsPremiumUser`, `IsOwnerOrReadOnly` permission classes are defined but unused; owner checks via queryset filtering.
6. `IsEmailVerified` enforced on: plagiarism check, paraphrase, grammar, humanize, ai-detect.
