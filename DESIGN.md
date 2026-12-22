---
version: alpha
name: academiaai
description: A dark editorial research lab. Near-black green-ink canvas, warm paper sheets for anything you read or write, and ONE accent, Proof Lime, that means "checked". Serif headlines, grotesk interface, mono for citations. Light theme flips the canvas to paper and keeps ink buttons.

colors:
  canvas-dark: "#0B0F0E"
  surface-dark: "#141A18"
  surface-raised-dark: "#1D2522"
  hairline-dark: "#26302C"
  text-on-dark: "#EFEBE1"
  muted-on-dark: "#9BA39E"
  canvas-light: "#F4F1EA"
  surface-light: "#FFFFFF"
  hairline-light: "#DDD8CB"
  text-on-light: "#101412"
  muted-on-light: "#4F5752"
  paper: "#EFEBE1"
  paper-text: "#101412"
  proof: "#C6F432"
  proof-pressed: "#A9D61F"
  on-proof: "#101412"
  flag-dark: "#FF6B4A"
  flag-light: "#B23A1E"
  ok-dark: "#5FD6A0"
  ok-light: "#1D6B4A"

typography:
  display-xl: {fontFamily: "Instrument Serif, Georgia, serif", fontSize: 96px, fontWeight: 400, lineHeight: 0.98, letterSpacing: -2px}
  display-lg: {fontFamily: "Instrument Serif, Georgia, serif", fontSize: 64px, fontWeight: 400, lineHeight: 1.02, letterSpacing: -1px}
  display-md: {fontFamily: "Instrument Serif, Georgia, serif", fontSize: 40px, fontWeight: 400, lineHeight: 1.1, letterSpacing: -0.5px}
  title: {fontFamily: "Geist, system-ui, sans-serif", fontSize: 20px, fontWeight: 600, lineHeight: 1.3}
  body: {fontFamily: "Geist, system-ui, sans-serif", fontSize: 16px, fontWeight: 400, lineHeight: 1.6}
  body-sm: {fontFamily: "Geist, system-ui, sans-serif", fontSize: 14px, fontWeight: 400, lineHeight: 1.5}
  label: {fontFamily: "Geist, system-ui, sans-serif", fontSize: 13px, fontWeight: 500, lineHeight: 1.3, letterSpacing: 0.2px}
  sheet: {fontFamily: "Instrument Serif, Georgia, serif", fontSize: 19px, fontWeight: 400, lineHeight: 1.7}
  mono: {fontFamily: "Geist Mono, ui-monospace, monospace", fontSize: 13px, fontWeight: 400, lineHeight: 1.5}

rounded: {none: 0px, sm: 4px, md: 8px, lg: 14px, pill: 9999px}
spacing: {xxs: 4px, xs: 8px, sm: 12px, md: 16px, lg: 24px, xl: 40px, xxl: 72px, section: 128px}

motion:
  quick: 150ms
  base: 260ms
  scene: 700ms
  ease: "cubic-bezier(.16,1,.3,1)"

components:
  button-primary: {backgroundColor: "{colors.proof}", textColor: "{colors.on-proof}", typography: "{typography.label}", rounded: "{rounded.pill}", padding: 12px 22px, height: 44px}
  button-primary-pressed: {backgroundColor: "{colors.proof-pressed}", textColor: "{colors.on-proof}"}
  button-secondary: {backgroundColor: transparent, textColor: "{colors.text-on-dark}", rounded: "{rounded.pill}", padding: 12px 22px, height: 44px}
  button-on-light: {backgroundColor: "{colors.text-on-light}", textColor: "{colors.canvas-light}", rounded: "{rounded.pill}", height: 44px}
  paper-sheet: {backgroundColor: "{colors.paper}", textColor: "{colors.paper-text}", typography: "{typography.sheet}", rounded: "{rounded.sm}", padding: 48px}
  panel: {backgroundColor: "{colors.surface-dark}", textColor: "{colors.text-on-dark}", rounded: "{rounded.lg}", padding: 24px}
  field: {backgroundColor: "{colors.surface-dark}", textColor: "{colors.text-on-dark}", rounded: "{rounded.md}", height: 48px, padding: 12px 16px}
  mark-proof: {backgroundColor: "{colors.proof}", textColor: "{colors.on-proof}"}
  mark-flag: {backgroundColor: "{colors.flag-dark}", textColor: "{colors.canvas-dark}"}
  margin-note: {backgroundColor: "{colors.surface-raised-dark}", textColor: "{colors.text-on-dark}", typography: "{typography.body-sm}", rounded: "{rounded.md}", padding: 12px 16px}
  citation-chip: {backgroundColor: "{colors.surface-raised-dark}", textColor: "{colors.proof}", typography: "{typography.mono}", rounded: "{rounded.sm}", padding: 2px 8px}
  top-nav: {backgroundColor: "{colors.canvas-dark}", textColor: "{colors.text-on-dark}", typography: "{typography.label}", height: 72px}
  sidebar: {backgroundColor: "{colors.canvas-dark}", textColor: "{colors.muted-on-dark}", typography: "{typography.label}", padding: 16px}
---

# AcademiaAI design system

## Concept
A dark research lab where paper is the hero. Everything you read or write sits on a warm **paper sheet**; everything around it is quiet ink. **Proof Lime** is the only accent and always means "checked" (a verified source, a passed test, the main action). Problems use Flag orange, never lime.

## Rules that stop it looking generic
- One accent. No blue, purple, cyan gradients, glass, glow or neon.
- Headlines are serif at large sizes; the interface is Geist; Geist Mono is for citations and numbers only.
- Left-aligned, asymmetric layouts. No rows of three identical cards. Maximum two card styles per page.
- Lime is a highlighter: marks, buttons, rings, one word per headline. Never a page background, never body text on light.
- Light theme: canvas becomes paper, buttons become ink on paper, lime appears only as a marker fill behind ink text. Flag and Ok switch to their `-light` colours.
- Contrast checked: text 16:1, muted 7:1, lime on ink 15:1, flag 6.9:1 (dark), 5.3:1 (light).

## Layout
- Container 1200, reading width 68 characters. Spacing from the tokens only.
- App shell: sidebar 248 (72 collapsed), top bar 72.
- Tool pages: one large paper sheet (7 of 12 columns) plus a margin column (5 of 12) for results, notes and sources. Below 900 px stack them.
- Landing sections use 128 px spacing; app pages 40 px.

## Motion
Easing `{motion.ease}`. Hover 150 ms, state change 260 ms, scene 700 ms. Motion shows cause and effect: a scan line while working, a lime mark when a check passes, a sheet lifting when you leave a page. No bounce, no looping decoration. Reduced motion: fades only.

## Components
Build these first and use only them: `paper-sheet`, `panel`, `field`, `button-primary`, `button-secondary`, `mark-proof`, `mark-flag`, `margin-note`, `citation-chip`, `top-nav`, `sidebar`, plus `UploadTray`, `ScanLine`, `ScoreRing`, `EmptyState`, `ErrorState`, `Toast`. No colour, radius or font value may appear in a page file.

## Every route uses the same pattern
Landing (film) · login, register, verify, forgot, reset (form panel beside a tilted paper sheet) · dashboard · plagiarism · AI detection · humanizer · paraphraser · grammar · format check · citations · research · writing analysis · compare · scan history · 404.

## Do not
Show data the API did not return; label demos "Demo"; use Stripe, Binance or any other brand's look. The Binance file this format comes from is a structure reference only.

## Done for a page
Both themes, 390 and 1440 px, keyboard, reduced motion, loading/empty/error states, no console errors, build and tests pass, screenshots reviewed.
