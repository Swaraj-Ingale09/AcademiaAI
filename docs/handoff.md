# Handoff — AcademiaAI frontend redesign

> Last session: Fri 25 Dec 2026. Read this first when resuming.
> Everything below was verified in-session unless marked ⚠️ OPEN.

---

## 1. Environment ground truth (do not re-discover)

- **Repo:** `D:\ALL PROJECTS DIRC\AcademiaAI`, branch `redesign-v2`.
- **No commit / push / pull** — user instruction (repo examined read-only).
- **Dev servers:** Vite on **port 3000 and 3001** (user views `localhost:3001`),
  started with `npm run dev` in `frontend/` (two instances; second auto-bumps to 3001).
  Backend python on **8000**; Vite proxy `/api` → 8000. All three must be running
  for real API data.
- **Restart dev servers after ANY `tailwind.config.js` edit** — the running
  Tailwind PostCSS process caches the config (symptom: new utilities missing on
  dev but present in `dist`).
- **PowerShell quirks:** `rg` not in PATH (use the grep tool / Git Bash);
  `Expand-Archive` broken (use `tar -xf`); `>` redirect writes UTF-16 (scripts
  must write their own UTF-8 files); npm transient `ECONNRESET` → retry with
  `--no-audit --no-fund`.
- **Playwright:** installed, chromium build v1260 downloaded. QA script:
  `frontend/scripts/qa-landing.mjs` → writes screenshots + `results.json` to
  `%TEMP%\academiaai-qa\`.
- **Dev-server CSS is double-backslash-escaped** in served module strings
  (`.bg-highlight\\/10` appears as `\\` in fetched text) — don't mistake that
  for a missing class.

## 2. Done (verified green)

### Phases 0–5 (earlier sessions)
- `docs/api-contract.md` (38 endpoints), `docs/feature-map.md`.
- Full Phase 1 foundation (tokens, base.css, tailwind/postcss/vite configs,
  fonts + pre-paint theme script), `lib/`, `stores/`, `api/` client + hooks,
  ~16 UI primitives, app shell, routing with lazy routes, all 18 pages.
- Legacy archived to `frontend/src/_legacy/` (excluded from tsconfig; never import).
- Root-cause fix: `base.css` was missing `@tailwind base/components/utilities`.
- `vite.config.ts` test block restored (jsdom + `src/test/setup.ts`), keeping
  user's port 3000 + proxy.
- **39/39 vitest tests** (6 files), `tsc --noEmit` clean, `npm run build` OK
  (18 route chunks).

### Phase 6 — landing film (this session)
New modules in `frontend/src/film/`:
- `useSmoothScroll.ts` — Lenis + GSAP ticker, `ScrollTrigger.refresh()` on load,
  all triggers killed on unmount. Gated on `useReducedMotion()`.
- `Preloader.tsx` — 00→100 counter + highlighter hairline, lifts away; once per
  session (`sessionStorage: academiaai-film-seen`); skipped for reduced motion.
- `SplitHeading.tsx` — word-mask reveals (`SplitHeading`) + scroll `Reveal`
  wrapper (Reveal animates its **direct children** — no data attributes needed).
- `Parallax.tsx` (scrub), `StickyStack.tsx` + `StackCard` (CSS sticky + scrubbed
  card layering; static list under reduced motion),
  `PinnedScene.tsx` (pin + scrub via `data-scrub-fade/out/x/y/scale/width`),
  `FooterReveal.tsx`.
- `HeroScene.tsx` (WebGL probe → static token-styled fallback, reduced-motion
  fallback) + `HeroCanvas.tsx` (R3F: drifting paper sheets, highlighter scan
  sweep, match ticks, pointer camera rig; reads live CSS tokens — no hex in JS).
- `pages/Landing.tsx` rewritten as the **7-chapter scroll film**: hero →
  01 Check (pinned scrub) → 02 Humanise (sticky stack) → 03 Cite (pinned short)
  → toolkit grid → proof band (parallax figures) → CTA + footer reveal.
  Demo labels + British English kept throughout.
- Film tokens in `tokens.css` (`--film-track 250vh`, `--film-track-short 220vh`,
  `--film-card-top 12vh`, `--film-card-gap 10vh`).
  `tailwind.config.js`: `height.film`, `height.film-short`.
  **`top-film` / `mb-film` live in `base.css` `@layer utilities`** — Tailwind v3
  has no `top`/`marginBottom` theme namespaces (they silently never generated).
  Note: unused `mb-film` is purged from builds until a class uses it (expected).

### Palette migration — "Highlighter and Ink" (user spec, this session)
- **`tokens.css`**: full dark + light colour blocks replaced. Dark canvas
  `#15130F`, surfaces `#221E19`/`#2E2822`, hairline `#3D362E`, text `#F4EFE4`,
  muted `#ADA596`. Light: `#F6F1E7`/`#FFFCF5`/`#DDD4C3`, text `#1C1914`,
  muted `#5F5A4E`. Roles: **highlight** `#FFE14D` (light text-accent `#7A6200`),
  **highlight-fill** `#FFE14D` (both themes — bright fill behind ink only),
  pressed `#F2D12A`, on-highlight `#15130F`, **correction** `#FF6B63` /
  `#B42318`, **sand** `#D9C7A3` / `#5C4A2E`. Old `--proof/--flag/--ok` GONE
  (verified 0 hits in dist).
- **`tailwind.config.js`**: all colours now
  `"rgb(from var(--x) r g b / <alpha-value>)"`. This **fixed a latent bug**:
  with plain `var()` colours Tailwind silently emitted NO rules for opacity
  modifiers — every `bg-highlight/10`, `border-correction/40`, `bg-canvas/80`
  tint was missing before. Now verified present in dist + dev.
- **173 renames across 35 files** (`frontend/scripts/rename-palette.mjs`,
  idempotent, class-scoped so prose like "not proof"/"flagged" untouched):
  `proof→highlight`, `flag→correction`, `ok→highlight`; focus classes
  (`ring-*`, `outline-*`, `focus:border-*`) → **sand** per palette rule.
- **Component variants renamed:** `Mark` `variant="highlight"|"correction"`
  (highlight = `bg-highlight-fill text-paper-text`; correction =
  `bg-correction text-canvas` so text flips readable per theme),
  `MarginNote` `variant="info"|"correction"|"highlight"` (info icon → sand),
  Dashboard ternary updated.
- **Fill vs accent rule:** anything carrying ink text uses `bg-highlight-fill`
  (primary Button, logos, CitationChip active, Mark highlight, custom auth
  pills); small indicators/tints use theme `bg-highlight` (olive in light —
  visible on paper, unlike bright yellow).
- `ScoreRing`: strokes moved to inline `style` (`var()` in SVG presentation
  attributes is unreliable). `Paraphraser` slider → `accent-highlight`.
- `base.css`: focus outline → sand; selection + skip-link → highlight-fill.
- `index.html` theme-color → `#15130F`; `public/favicon.svg` → `#FFE14D`/`#15130F`.
- **`DESIGN.md` updated** (source of truth): new colours block, description,
  concept/rules (3 roles, never side-by-side, focus ring sand 2px/2px),
  components `mark-highlight`/`mark-correction`, contrast numbers.
- React Router v7 future flags enabled on `<BrowserRouter>` (console clean).

### BUG 1 — hero H1 at 16px — ✅ FIXED (this session)
- `cn.ts` now uses `extendTailwindMerge` with a custom **font-size** class group
  (`display-xl/lg/md, title, body, body-sm, label, sheet, mono`). Regression
  tests added in `cn.test.ts` (`cn("text-display-xl", "text-ink")` keeps both).
- Verified in browser: `getComputedStyle(h1).fontSize === "96px"`.

### BUG 2 — grey R3F sheets — ✅ FIXED (this session)
- `flat` (NoToneMapping) added to `<Canvas>` in `film/HeroCanvas.tsx`, lights
  trimmed; hero container opacity settled at `opacity-80`.
- Pixel-sampled screenshots confirm warm paper tone (R>G>B) in both themes.

### Fulfilment batch 1 — motion modules (this session)
New in `frontend/src/film/`: `ScrollProgress`, `CursorSpotlight`, `DepthGrid`,
`KineticType` (scrubbed highlighter word-swipe), `Marquee` (duplicated −50%
loop), `Counter`, `Magnetic`, `HighlightSwipe` (SVG stroke draw),
`FloatingChips`, `Tilt`, `HorizontalScroll` (pinned gallery; static snap
fallback ≤1023px/reduced), `useMediaQuery` (in `lib/`).
Integrated in `Landing.tsx`: hero chips/tilt/magnetic CTAs, marquee band,
kinetic interlude, horizontal toolkit gallery, counted proof band.

### Fulfilment batch 2 — cinematography (this session)
- New: `VelocitySkew` (scroll-velocity lean), `ScrollBand` (oversized display
  type, opposite-direction ghost row), `ScrollExit` (hero camera pull-away),
  `FilmGrain` (global, mounted in `App.tsx`), `DustField` (hero motes),
  `DrawLine` (scrubbed hairline), `ui/Accordion` (FAQ).
- Upgrades: `SplitHeading` **`scrub` prop** (words tied to scroll); `PinnedScene`
  `data-scrub-clip` (inset wipe) + `data-scrub-rotate`; `StickyStack` cards tilt
  ±4° in / counter-rotate beneath; marquee track wrapped in `VelocitySkew`.
- `Landing.tsx`: ghost chapter numerals ("01"/"03", scale 2.8, ink/5),
  clip-wipes on demo sheet + reference panel, ScrollBand A ("Prove everything
  you write") / B ("Ten tools, one bench", reverse), **"How it works"** section
  (`id=how`, DrawLine connector, 3 steps), **FAQ** section (`id=faq`,
  Accordion, 5 items incl. safe AI-score wording), header anchor nav
  (How it works / Tools / FAQ via `goTo()` smooth scroll), enriched 4-column
  footer (Tools / Account / On this page — all real routes).
- Keyframes locations: **grain** → `design/base.css` (`.film-grain`,
  `.film-grain-still`); **marquee** → `tailwind.config.js` (restart dev
  servers after editing it).
- All motion gated on `useReducedMotion()`; pointer effects on `(pointer: fine)`.

### Cinematic pass — full-scroll motion (this session)
User directive: "more cinematic, full of motion assets, complete scroll
animation". Applied on top of the enrichment batch:
- **Page-wide ambient layer** — fixed `DustField` + `CursorSpotlight` mounted
  once after `Preloader` (z-0, aria-hidden), removed from hero. `CursorSpotlight`
  rewritten: its listener sat on a `pointer-events-none` root (dead); now a
  `fixed inset-0` layer reading `window pointermove` — the light pool works
  page-wide on `(pointer: fine)`.
- **Every section dressed**: `DrawLine` hairline under each mono label;
  `VelocitySkew` leans (max 3) on interlude statement, how-steps ol, proof
  figures, FAQ heading; `Parallax` drift on moves list, each how-step
  (0.03+i·0.02), CTA panel (0.05); `Reveal` around Accordion; ghost numerals
  `04` (tools, Parallax 0.1) / `05` (proof, 0.12) / `?` (FAQ, 0.1) — scale 2.8,
  ink/5, `data-decorative`.
- **Third ScrollBand** "Upload. Scan. Export." between how and tools.
- **FloatingChips** annotations: ch01 sheet (`line-level cites` highlight,
  `every match named`), proof band (3: no-card / free-scans / demo-labelled),
  CTA (2: first-scan / verify-by-email). All `aria-hidden data-decorative`.
  **Paint-order fix:** chips sit in transformed containers (GSAP transform →
  stacking context at z0), so chips roots get `z-10` (ch01, over sheet) /
  `z-20` (proof, over panel) — previously only slivers poked out.
- **Capture truth fix** `scripts/capture-scroll.mjs`: was `behavior:"smooth"`
  + 900 ms → fired mid-flight and lied (probe-scrub proved DOM correct at
  every y). Now instant `scrollTo` + 1200 ms settle; logs `[data-scrub-fade]`
  opacity per frame. 18 frames, 0 errors.
- **Probe gotchas learned:** `FooterReveal` runs `gsap.from(panel,
  yPercent:18)` — rects measured at scroll 0 are +173px off; measure after a
  walked-down scroll. A perceived "FAQ inside t17" was a misread — verify
  frame at y=14579 matches capture (CTA + footer only).

### Hollywood pass — film-direction systems (this session)
User directive: "movie-like animation exactly similar to the reference
landing pages" — the previous pass still read too minimal. Re-engineered
as continuous scrubbed systems, not one-shot fades:

**New primitives (`frontend/src/film/`):**
- ~~`LeaderBridge.tsx`~~ — Academy countdown leader — **REMOVED this
  session**: user called the scene clock "ancient". Component file, both
  Landing usages, import, `--film-bridge` token and tailwind
  `film-bridge` height all deleted (tailwind edit ⇒ servers restarted).
- `ViewfinderHUD.tsx` — fixed z-30 (under topbar 40) frame brackets +
  gate ticks + SMPTE timecode (scrollY at 24 fps), `hidden lg:block`,
  reduced-motion off.
- `ScrambleText.tsx` — title-sequence decode (IO threshold 0.4, sr-only
  twin + aria-hidden animated span). Used on hero eyebrow + 5 section
  labels + rails (PinnedScene/StickyStack/HorizontalScroll captions).
- `LightSweep.tsx` — anamorphic highlighter rake looping over the hero
  (via-highlight/10, delay 1.4 / dur 2.2 / repeatDelay 7).
- `gateWeave.ts` — projector gate weave (±1.8px organic drift) attached
  to scene CONTENT containers only (never scrub targets) in PinnedScene
  + StickyStack; detach zeroes the transform.
- `CameraRig.tsx` — the floating camera: scrubbed scale 0.94→1→1.05 +
  y drift + ±0.5° handheld tilt across the whole traverse. Wrapped on
  interlude / how / proof / FAQ (NEVER on pinned/sticky — transform
  breaks their positioning).
- `SceneGrade.tsx` — fixed z-1 vignette + highlight/correction wash that
  travels the full page with scroll (scrub 1.2).
- `Cursor.tsx` — dot + lag ring (gsap.ticker lerp), scales 2.1× over
  interactive targets, mix-blend-difference, pointer:fine only.

**Upgrades:**
- `VelocitySkew` — motion blur (≤3.5px, written only on change) + toggles
  `.chromatic-split` (color-mix text-shadow on --correction/--sand) at
  |skew| ≥ max·0.62; cleanup removes class/transform.
- `Reveal` (SplitHeading.tsx) — new `scrub` mode: scroll-linked rack
  focus (blur 7→0, stagger 0.14, start top 92% end top 46%) instead of
  one-shot autoplay. Applied to interlude/how/proof/FAQ reveals.
- `SplitHeading` — words now rise with `rotationX -75` +
  `transformPerspective 700` (3D title-sequence tumble) in both scrub
  and one-shot paths.
- `Parallax` — new `x` prop (lateral travel as fraction of own width):
  proof panel 0.05 + rotate −0.3, proof figures ±0.07 alternating, ghost
  numerals 04/05/? ±0.05–0.06, interlude list −0.05. Assets sweep
  across frame instead of only bobbing.
- `Marquee` — CSS loop replaced with GSAP ticker: cruise speed +
  scroll-velocity surge (fast flicks whip the band, decay 0.05).
- `StickyStack` — DOF: incoming blur(10)→0, outgoing →blur(9) in fromTo;
  weave + decode rails.
- `PinnedScene` — iris `circle(0→75%)` dur 0.16 (completes before pin);
  weave + decode foot rails; `contentRef`.
- `HorizontalScroll` — decode label/caption.

**Landing integration:** `<SceneGrade />` + `<Cursor />` + `<ViewfinderHUD />`
mounted at root; hero `<LightSweep />` + eyebrow `<ScrambleText delay={1400} />`;
two `<LeaderBridge>` (reel/scene 01 "Check every claim" before ch01,
reel/scene 02 "Write like a person" before ch02); CameraRig × 4; scrub
reveals × 5; lateral travel as above; labels decoded × 5 (footer nav
"The whole bench" link left as plain text on purpose).

**Environment incidents fixed:**
- `tailwind.config.js` edited → restarted dev servers (3000 fresh,
  3001 via `npm run dev -- --port 3001` background). Vite does
  auto-`page reload tailwind.config.js` anyway.
- **Postgres "too many clients"**: 200 conns held by the `manage.py
  runserver` pair → `Restart-Service` needs admin (failed), so killed
  both PIDs and relaunched runserver in background; login probe HTTP 200.
  `psycopg2.connect(DATABASE_URL)` direct fails on `@` in password
  (libpq first-@ split) — parse with urllib + kwargs instead.
- New diagnostic: `frontend/scripts/probe-sections.mjs` (section
  top/height map — use instead of inferring sections from frames;
  frame↔section attribution from images has been unreliable).

### Ivory palette + clock removal + 3D depth pass (this session)
User: apply the shared ivory table; "check every claim" scroll feels
stuck → make it quick and fast; countdown scene clock is "ancient" →
remove; keep raising the bar — "3D animated scroll, movie scene, like
god created a website".

**Ivory light palette (user table, applied verbatim):**
- `[data-theme="light"]` in tokens.css: canvas `#F3EFE8`, surface/
  paper `#FFFFFF`, hairline `#D9D4CA`, text `#161616`, muted `#6A665F`,
  highlight/fill `#7D6544`, pressed `#6A573C`, on-highlight `#FFFFFF`
  (white on champagne 5.5:1), correction `#8E4A4A`, sand `#4F5660`.
- **Light is now the DEFAULT theme**: `themeStore.readInitialTheme()`
  → "light"; `index.html` `data-theme="light"` + theme-color `#F3EFE8`.
  Dark unchanged, toggle still works. Bright yellow does NOT appear in
  the light theme — champagne is the accent (open question resolved).
- `Mark.tsx`: `text-paper-text` → `text-highlight-on` so ink-on-fill
  never fails in either theme.
- ✅ DESIGN.md colour/contrast tables updated to ivory this session.

**Countdown LeaderBridge REMOVED** — see struck entry above.

**"Stuck" ch01 fix + snappier scrub everywhere:**
- Root cause: PinnedScene built all content by t≈0.35 of the track,
  then ~45% of scroll was dead (only the ghost numeral drifted), plus
  laggy `scrub: 0.8`.
- PinnedScene: `scrub 0.8→0.3`; NEW `data-scrub-3d` (two-segment: in
  rotationY −40→0 / z −260→0 / x 10→0 over 0–0.45 with
  transformPerspective 1400; out rotationY→12 / z→−40 over 0.45–1);
  full-track content creep `scale 1→1.04` (rides the same GSAP cache
  as gateWeave's x/y — no fight).
- StickyStack: incoming cards start `z: −320, transformPerspective
  1200` and fly out of depth to z 0; `scrub 0.6→0.3`.
- Scrub lag reductions (motion answers the scrollbar immediately):
  CameraRig 0.8→0.4, HorizontalScroll 0.8→0.3, ScrollExit 0.7→0.4,
  ScrollBand 0.4/0.6→0.3/0.4, KineticType 0.6→0.3, DrawLine 0.5→0.3,
  HighlightSwipe 0.5→0.3, FooterReveal 0.6→0.4, Parallax 1→0.5,
  SplitHeading scrub + Reveal scrub 0.5→0.3.

**Five new film systems (`frontend/src/film/`):**
- `MouseDepth.tsx` — pointer diorama: root rotates rotationY/X toward
  the cursor (quickTo 0.7s, maxTilt 6°, GSAP transformPerspective 1400
  + CSS `perspective: 1400px`, stage `preserve-3d`); children with
  `data-depth` get GSAP z so near layers swing wider. Hero rig: copy
  `−24` (far plane), sheet `+64` (near plane). `(pointer: fine)` only.
- `Aurora.tsx` — three gel pools (highlight/sand/correction at 10–15%
  color-mix, blur 90–100px) drift and breathe (sine yoyo 17–27s,
  staggered). Mounted in hero + final CTA; static under reduced motion.
- `DollyZoom.tsx` — Hitchcock vertigo: three concentric hairline lens
  rings swell scale 0.55→1.45 + rotate −10→0 (staggered, scrub 0.3)
  while the subject counter-scales 1→0.96. Wrapped on the interlude.
- `WordCycle.tsx` — title-sequence word cut: slots slide ±115%
  (power2.in out / power3.out in) and the container width re-measures
  against a hidden sizer; effect keyed on content (inline arrays don't
  restart the cut); reduced motion holds word one. CTA headline now
  "Bring your next draft./essay./thesis./paper." — aria-label carries
  the sentence for screen readers.
- `FilmEdge.tsx` — sprocket perforations fixed on both viewport edges
  (22px, lg+, z-20): inner strip `y = −((progress·1440) % 36)` — 40
  whole pitches per reel, wraps exactly on the period so it never
  stutters; renders nothing under reduced motion.

**Landing wiring:** `<FilmEdge />` at root (beside ViewfinderHUD);
hero `<Aurora />` + `<MouseDepth>` around the grid (data-depth −24/+64)
+ hero chips `z-10` (fix: "CrossRef verified" chip was painted under
the sheet, text clipped mid-word); interlude `<DollyZoom>`; CTA
`<Aurora />` + WordCycle headline (replaces SplitHeading there).

**Ch01/ch03 3D:** ch01 left column `+data-scrub-y`, sheet wrapper
`data-scrub-scale → data-scrub-3d`, matches card `+data-scrub-x`; ch03
reference-column wrapper gets `data-scrub-3d` on the PARENT (no
duplicate opacity tweens on one element).

### Phase 7b — perf budgets — ✅ GREEN 26/26 (this session)

**Probe:** `frontend/scripts/perf-probe.mjs` — runs against the PRODUCTION
build via `vite preview` (port **4173**, `/api`→8000 proxy added to
`preview` in vite.config.ts), instruments rAF/longtask/layout-shift via
`addInitScript`, wheels through Lenis to the bottom, measures **desktop
1440×900 + mobile 390×844**. Exits non-zero on any violation.
Diagnostics: `perf-diag.mjs` (CLS sources + long-task timing),
`fps-ab.mjs` (per-layer FPS isolation), `pin-continuity.mjs` /
`pin-release.mjs` (pin-boundary jump proof).

**Budgets (all passing):**

| Budget | Desktop | Mobile |
|---|---|---|
| avg FPS during scroll | **55** (≥48) | **60** (≥40) |
| boot long tasks / total | **0 / 0 ms** (≤8 / ≤2000) | 0 / 0 ms |
| scroll long tasks / total | **0 / 0 ms** (≤2 / ≤100) | 0 / 0 ms |
| rAF loops avg/frame | 5.5 (≤14) | 4.2 (≤14) |
| JS initial (excl. deferred three.js) | **566 kB** (≤700) | 566 kB |
| JS total | 1362 kB (≤1600) | 1362 kB |
| DOM nodes | 872 (≤2600) | 852 |
| pin spacers | 3 (≤12) | 2 |
| **CLS (real)** | **0** (≤0.1) | **0.004** |
| page errors | 0 | 0 |
| scroll reached bottom | yes | yes |

**What was fixed to get there (desktop FPS 33 → 55, boot 1481 ms → 0):**
- `HeroCanvas` — R3F `frameloop` now `never` when the hero leaves the
  viewport (was rendering the WebGL scene forever, 14 000 px away).
- `DustField` — motes stop painting off-screen (IntersectionObserver).
- `Aurora` — dropped `blur-[90px]/[100px]`; the radial gradients were
  already soft, the filter was pure repaint cost.
- `FilmGrain` — dropped full-screen `mix-blend-overlay` (forced a
  re-composite of the entire page every frame); opacity 0.055 → 0.07.
- Sticky headers (`Landing` + `AppShell`) — dropped `backdrop-blur-sm`
  (Chromium snapshots the backdrop behind the bar every frame) for
  `bg-canvas/95`. **+10 fps on its own.**
- `SplitHeading` — removed `will-change-transform` from **every word**
  (one compositing layer per word across all headings). **+11 fps.**
- `vite.config.ts` `manualChunks` — react / gsap / three / motion /
  query / forms. Boot's single **1481 ms** task → max **523 ms** → now
  **0** long tasks; `index` 346 kB → 43 kB.
- **Fonts self-hosted** (`src/design/fonts.css`, 4 files in
  `public/fonts/`, ~80 kB latin subsets; Geist is variable so one file
  covers 400–600). Google Fonts CDN + `preconnect` removed from
  `index.html`, replaced with local `rel=preload` for Geist + Instrument
  Serif. **Killed the 0.13 font-swap CLS and the ~7.7 s CDN load.**
- `perf-probe` itself: fixed `performance.timeToInteractive` (does not
  exist → NaN → JS-initial always 0); split boot vs scroll long-task
  budgets.

**CLS pin exemption (documented, evidence-based):** Chrome reports
phantom layout-shift entries every time GSAP toggles a pin between
`position:fixed` and static (5.5 desktop / 4.0 mobile in the raw
number). `pin-continuity.mjs` + `pin-release.mjs` sample the pinned
element's viewport-relative top across **every** engage and release
boundary: **worst 0 px jump, all continuous** — the visual position never
discontinuities, so these are accounting artifacts. The probe tallies
entries whose sources all sit inside `.pin-spacer` separately
(`INFO … CLS (pin artifacts, exempt)`) and budgets only real shifts.
The one real CLS (font swap) is gone via self-hosting.

### QA state at stop (all green — this session's full gate)
- `npx tsc --noEmit` → clean. `npm run test:run` → **40/40**. `npm run build`
  → OK (~5–6 s; vendor chunks split, three.js isolated from the entry).
- **`node scripts/perf-probe.mjs` → 26/26 budgets, PERF GREEN** (table in
  the Phase 7b section above).
- `node scripts/qa-landing.mjs` → **0 errors** × 5 scenarios; page height
  **15,654px** desktop / **14,773px** mobile (post-LeaderBridge-removal:
  was 18,892/17,809 − 2×180vh bridges ✓).
- `node scripts/qa-a11y.mjs` → **18 route/theme scans: 0 violations,
  0 console errors** (ivory contrast verified in the light sweep).
- `node scripts/capture-scroll.mjs` → 18 frames, 0 errors, **run twice:
  `THEME=dark` and `THEME=light`** (light is the default the user sees);
  frames reviewed: hero (Aurora glow + FilmEdge rails + chips on sheet),
  ch01 3D swing full-frame, sticky rack focus, interlude DollyZoom rings,
  CTA WordCycle mid-cut ("Bring your next essay."), footer — dense
  throughout, both themes.
- **ViewfinderHUD SMPTE timecode removed** (user request) — now static
  frame brackets + gate ticks only; also drops a per-frame `gsap.ticker`
  callback. Verified `timecode present: false`.

---

## 3. ⚠️ OPEN

- **Phase 7a a11y COMPLETE — green:** `@axe-core/playwright` + `qa-a11y.mjs`
  exist; QA account `qa-suite@academiaai.test` / `QaSuite2026!`; fixes were
  persistent underlines (Login/Register links), `data-decorative` on ScrollBand
  + ghost numerals, axe `.exclude("[data-decorative]")`. 18 scans 0/0.
- **Phase 7b perf budgets COMPLETE — green 26/26** (see section above).
- **Phase 7c** Playwright e2e (`test:e2e` script exists, no config/tests yet).
- **Phase 7d** DESIGN.md "Done for a page" checklist.
- **O3** AI-detection disclaimer wording — pending user decision.
- **O4** export formats — pending user decision.

### ✅ LIGHT theme "ivory" palette — APPLIED this session (DESIGN.md synced ✓)
Applied exactly as the user supplied it (light is now the default theme;
dark unchanged). Reference table — do not lose:

| Token | Hex | Use | Contrast |
|---|---|---|---|
| ivory | `#F3EFE8` | Page background | — |
| surface | `#FFFFFF` | Sheets, panels | — |
| hairline | `#D9D4CA` | Borders | — |
| text | `#161616` | Primary text | 15.8:1 on ivory |
| muted | `#6A665F` | Secondary text | 5.0:1 on ivory |
| champagne | `#7D6544` | Verified marks, accents | 4.8:1 on ivory |
| rosewood | `#8E4A4A` | Errors and problems | 5.7:1 on ivory |
| pewter | `#4F5660` | Information, links | 6.5:1 on ivory |

Mapping used: ivory→`--canvas` light, surface→`--surface`/`--paper`
light, hairline→`--hairline` light, text→`--ink`/`--paper-text` light,
muted→`--muted` light, champagne→`--highlight`/`--highlight-fill` light
(white `--on-highlight` on it = 5.5:1), rosewood→`--correction` light,
pewter→`--sand` light. Resolved question: no bright yellow in light —
champagne is the accent. DESIGN.md colours + rules + contrast numbers
updated to match this session ✓.

---

## 4. Next sequence

1. **Phase 7 hardening (7a a11y done ✓, Hollywood pass done ✓):**
   - 7b Perf budgets: measure `FilmGrain` + `DustField` + page-wide rAF +
     VelocitySkew/Parallax/CameraRig/marquee-ticker instance counts
     (grain is transform-only; DustField caps motes at 70; new costs:
     gateWeave ticks, HUD ticker, ScrambleText rAFs, blur filters,
     chroma toggles, SceneGrade wash scrub); consider HeroCanvas chunk.
   - Playwright e2e for auth + one tool flow (`test:e2e` script, no config).
   - DESIGN.md "Done for a page" checklist (both themes, 390/1440, keyboard,
     reduced motion, loading/empty/error, no console errors).
   - Consider extending cinematic treatment to interior pages (user called the
     full site "blank" — landing is dense now, interior pages less so).
2. Full gate after any change: `npx tsc --noEmit` · `npx vitest run` ·
   `npm run build` · `node scripts/qa-landing.mjs` (restart dev servers first
   if tailwind config changed).
3. Resolve open user decisions **O3**, **O4**.

## 5. Key file map

| Area | Path |
|---|---|
| Handoff (this file) | `docs/handoff.md` |
| Design source of truth | `DESIGN.md` (palette updated) |
| Tokens (all values) | `frontend/src/design/tokens.css` |
| Base/reset/film utilities | `frontend/src/design/base.css` |
| Tailwind mapping (alpha-value pattern!) | `frontend/tailwind.config.js` |
| Class merge (twMerge font-size fix) | `frontend/src/lib/cn.ts` |
| Film modules (29 components + gateWeave + useSmoothScroll) | `frontend/src/film/*` |
| Landing film page | `frontend/src/pages/Landing.tsx` |
| 3D scene (flat tone mapping) | `frontend/src/film/HeroCanvas.tsx` |
| QA scripts (landing/a11y/capture/probes) | `frontend/scripts/qa-*.mjs`, `capture-scroll.mjs`, `probe-sections.mjs` |
| Palette rename script (idempotent) | `frontend/scripts/rename-palette.mjs` |
| API contract / feature map | `docs/api-contract.md`, `docs/feature-map.md` |
