# Frontend Extreme Audit — AcademiaAI

**Scope:** `frontend/` (React 18 + TS + Vite SPA). **Date:** 2026-12-27.
**Verdict:** Visually polished and well-structured, but not production-hardened. Below are the critical gaps, ranked by blast radius, plus a "do / don't" playbook.

---

## 1. Security (highest blast radius)

### DO
- **Migrate fully to httpOnly cookies.** `authStore.ts` still writes `access`/`refresh` to `localStorage` (XSS-stealable). The TODO comments admit it. Remove localStorage token storage; rely on `CookieJWTAuthentication` + `withCredentials`. Delete the `Authorization: Bearer` interceptor fallback.
- **Add CSP + security headers** in `nginx/` and `vite` preview. At minimum: `Content-Security-Policy`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy`.
- **Sanitize any rendered user/LLM content.** Pages like `PlagiarismCheck`, `AIDetector` render backend strings; ensure no `dangerouslySetInnerHTML` without DOMPurify. Grep shows none today — keep it that way; add a lint rule.
- **Validate env at build time.** `config/env.ts` throws only in dev; in prod a missing `VITE_API_URL` silently falls back to `/api`. Fail the build instead.

### DON'T
- Don't keep the dual cookie+localStorage auth "transition" indefinitely — it's the single biggest XSS exposure.
- Don't trust `is_admin` from the client for gating; you already 403 server-side — keep that, and don't add client-side "admin routes" that fetch admin data before the check resolves (race → flash of forbidden UI).

## 2. Correctness / reliability

### DO
- **Wrap lazy chunks in an error boundary with retry.** `App.tsx` uses `<Suspense>` but a failed chunk (network blip) leaves the spinner forever. Add a `ChunkErrorBoundary` that offers "Retry" and reloads the chunk.
- **Guard `localStorage` JSON parsing.** `authStore` and `api.ts` do `JSON.parse(localStorage.getItem("tokens") || "null")` with no try/catch. A corrupted entry throws on every request. Wrap in try/catch → treat as null.
- **Fix theme flash.** `themeStore.getInitialTheme()` reads storage but never applies the class to `<html>` until `toggleTheme`. Result: wrong theme on first paint. Apply class in an IIFE before React mounts (in `index.html`).
- **Enable React Router v7 future flags** to silence the console warnings and prepare for v7: `v7_startTransition`, `v7_relativeSplatPath`.
- **Cancel in-flight requests on unmount.** react-query handles queries, but `PlagiarismCheck` polling (`getScanStatus`) must use `AbortController`/`signal` and stop on unmount — otherwise setState-after-unmount warnings.
- **Stop unbounded cache keys.** `AdminDashboard` uses `queryKey: ["health", refreshKey]` with `refreshKey` incrementing every 30s forever → cache grows. Use a stable key + `refetchInterval`.

### DON'T
- Don't call `window.location.href = "/login"` from the axios interceptor on auth pages — you already guard with `onAuthPage()`. Keep that guard; extend it to `/verify-email-required`.
- Don't derive `loading` from `healthLoading || metricsLoading` and then render skeletons keyed to it — a single slow endpoint blanks the whole dashboard. Use per-card loading.

## 3. Performance

### DO
- **Remove unused `recharts`** (comment in vite config admits it's unused) — saves ~400kB.
- **Don't warm the WebGL chunk globally.** `void import("@/scenes/HeroScene")` in `App.tsx` downloads ~870kB on every route, including dashboard. Gate it behind `location.pathname === "/"`.
- **Virtualize long lists** (`UsersTable`, `ActivityStream`, scan history) with `@tanstack/react-virtual`.
- **Memoize heavy renders.** `AdminDashboard` recomputes `healthCards`/`metricCards` arrays every render. Wrap in `useMemo`.
- **Code-split admin panels** (`AdminOverviewPanel`, `FeatureUsagePanel`, `UsersTable`, `ActivityStream`) via `lazy()` — they're only needed for admins.
- **Drop framer-motion from hot paths** where CSS transitions suffice (sidebar collapse already animates width via motion — expensive). Prefer CSS for the rail width.

### DON'T
- Don't ship `sourcemap: false` + `drop_console` in prod without an error reporter — you lose all debugging. Add Sentry first, then drop console.
- Don't run `setInterval(refresh, 30000)` on dashboards that users leave open for hours with no visibility check. Pause when `document.hidden`.

## 4. Accessibility (a11y)

### DO
- Add `aria-live="polite"` regions for async result updates (scan progress, toasts already cover some).
- Ensure keyboard navigation: sidebar links are focusable (yes), but the mobile drawer lacks focus trap + ESC-to-close.
- Color contrast: `text-surface-400` on white in light mode — verify WCAG AA; many `text-[10px]` labels are borderline.
- Respect `prefers-reduced-motion`: framer-motion animations should be disabled via `useReducedMotion`.

### DON'T
- Don't use `motion.div` for purely decorative elements without `aria-hidden`.

## 5. State / data layer

### DO
- **Centralize query keys** in a `queryKeys.ts` factory to avoid string drift.
- **Add optimistic updates + rollback** for mutations (none visible today).
- **Use `staleTime` per query**, not a single global 5min — health should be 0, user profile 5min.
- **Add a global error boundary at QueryClient level** (`QueryCache.onError`) to surface 5xx as toasts.

### DON'T
- Don't store server state in Zustand (you correctly use react-query for data). Keep Zustand for auth/theme/UI only.

## 6. Testing

### DO
- Fix the `act()` warnings in `Dashboard.test.tsx` (wrap async renders).
- Add tests for: `api.ts` interceptor (refresh flow), `ProtectedRoute`, each feature page's submit flow, error states.
- Add **Playwright/Cypress E2E** for the critical path: register → verify email → login → run scan → view history.
- Add **a11y tests** (axe) in CI.
- Track coverage; current 21 tests for ~40+ components is <5% component coverage.

### DON'T
- Don't mock the whole API in unit tests for integration-critical flows — use MSW (already set up) and test real request shapes.

## 7. DX / build

### DO
- Add `tsc --noEmit` to CI (already in build) plus `eslint` with `--max-warnings 0`.
- Add bundle analyzer (`rollup-plugin-visualizer`) to track chunk sizes.
- Add pre-commit (husky + lint-staged) for format/lint.
- Pin Node version via `.nvmrc`.

### DON'T
- Don't keep `node_modules` committed-ish (it's gitignored, fine) but ensure `package-lock.json` is the source of truth — it is.

## 8. Observability

### DO
- Add Sentry (or equivalent) with source maps uploaded at build (re-enable `sourcemap: true` for prod with hidden maps).
- Add Web Vitals reporting (`web-vitals` → analytics).
- Add a `/health`-style client ping to detect backend unreachability (you already show proxy 502 message — good).

---

## Top 10 "do first" (ordered)

1. Remove localStorage tokens → httpOnly cookies only (authStore + api interceptor).
2. Wrap localStorage JSON.parse in try/catch.
3. Apply theme class before mount (fix flash).
4. Gate HeroScene warm-import to `/`.
5. Remove unused `recharts`.
6. Add chunk-error boundary with retry.
7. Pause polling/refresh when tab hidden.
8. Enable router future flags.
9. Virtualize UsersTable/ActivityStream.
10. Add Sentry + Web Vitals.

## "Don't" summary
Don't trust client flags for security, don't warm heavy chunks globally, don't grow cache keys unbounded, don't ship without an error reporter, don't leave `act()` warnings, don't render without reduced-motion respect.