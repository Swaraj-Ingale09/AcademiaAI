---
version: alpha
name: academiaai
description: A dark editorial research lab. Warm ink canvas, off-white paper sheets for anything you read or write, and ONE accent, highlighter yellow — the colour students mark text with — that means "checked". Correction red appears only for errors; warm sand handles links, helper text and the focus ring. Serif headlines, grotesk interface, mono for citations. Light theme is the default at runtime: an ivory canvas with white sheets and champagne as the accent.

colors:
  # Dark theme (default)
  canvas-dark: "#15130F"
  surface-dark: "#221E19"
  surface-raised-dark: "#2E2822"
  hairline-dark: "#3D362E"
  text-on-dark: "#F4EFE4"
  muted-on-dark: "#ADA596"
  # Light theme (ivory — default at runtime)
  canvas-light: "#F3EFE8"
  surface-light: "#FFFFFF"
  surface-raised-light: "#FFFFFF"
  hairline-light: "#D9D4CA"
  text-on-light: "#161616"
  muted-on-light: "#6A665F"
  # Paper sheets — always warm, both themes
  paper-dark: "#F4EFE4"
  paper-light: "#FFFFFF"
  paper-text-dark: "#15130F"
  paper-text-light: "#161616"
  # Highlight — marked or checked (the highlighter)
  highlight: "#FFE14D"
  highlight-light: "#7D6544"
  highlight-fill: "#FFE14D"
  highlight-fill-light: "#7D6544"
  highlight-pressed: "#F2D12A"
  highlight-pressed-light: "#6A573C"
  on-highlight: "#15130F"
  on-highlight-light: "#FFFFFF"
  # Correction — errors and problems only
  correction-dark: "#FF6B63"
  correction-light: "#8E4A4A"
  # Sand — information, links, focus ring
  sand-dark: "#D9C7A3"
  sand-light: "#4F5660"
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
  button-primary: {backgroundColor: "{colors.highlight-fill}", textColor: "{colors.on-highlight}", typography: "{typography.label}", rounded: "{rounded.pill}", padding: 12px 22px, height: 44px}
  button-primary-pressed: {backgroundColor: "{colors.highlight-pressed}", textColor: "{colors.on-highlight}"}
  button-secondary: {backgroundColor: transparent, textColor: "{colors.text-on-dark}", rounded: "{rounded.pill}", padding: 12px 22px, height: 44px}
  button-on-light: {backgroundColor: "{colors.text-on-light}", textColor: "{colors.canvas-light}", rounded: "{rounded.pill}", height: 44px}
  paper-sheet: {backgroundColor: "{colors.paper}", textColor: "{colors.paper-text}", typography: "{typography.sheet}", rounded: "{rounded.sm}", padding: 48px}
  panel: {backgroundColor: "{colors.surface-dark}", textColor: "{colors.text-on-dark}", rounded: "{rounded.lg}", padding: 24px}
  field: {backgroundColor: "{colors.surface-dark}", textColor: "{colors.text-on-dark}", rounded: "{rounded.md}", height: 48px, padding: 12px 16px}
  mark-highlight: {backgroundColor: "{colors.highlight-fill}", textColor: "{colors.on-highlight}"}
  mark-correction: {backgroundColor: "{colors.correction-dark}", textColor: "canvas tone ({colors.canvas-dark} in dark / {colors.canvas-light} in light)"}
  margin-note: {backgroundColor: "{colors.surface-raised-dark}", textColor: "{colors.text-on-dark}", typography: "{typography.body-sm}", rounded: "{rounded.md}", padding: 12px 16px}
  citation-chip: {backgroundColor: "{colors.surface-raised-dark}", textColor: "{colors.highlight}", typography: "{typography.mono}", rounded: "{rounded.sm}", padding: 2px 8px}
  top-nav: {backgroundColor: "{colors.canvas-dark}", textColor: "{colors.text-on-dark}", typography: "{typography.label}", height: 72px}
  sidebar: {backgroundColor: "{colors.canvas-dark}", textColor: "{colors.muted-on-dark}", typography: "{typography.label}", padding: 16px}
---

# AcademiaAI design system

## Concept
A dark research lab where paper is the hero. Everything you read or write sits on a warm **paper sheet**; everything around it is quiet ink. **Highlighter yellow** is the only accent and always means "checked" (a verified source, a passed test, the main action). Problems use correction red, never yellow. Sand handles links, helper information and the focus ring.

## Rules that stop it looking generic
- One accent. No blue, purple, cyan gradients, glass, glow or neon.
- Headlines are serif at large sizes; the interface is Geist; Geist Mono is for citations and numbers only.
- Left-aligned, asymmetric layouts. No rows of three identical cards. Maximum two card styles per page.
- Yellow is a highlighter: marks, buttons, rings, one word per headline. Never a page background, never body text on light.
- Light theme (ivory, the default at runtime): canvas `#F3EFE8`, white sheets, hairline `#D9D4CA`, ink `#161616`. Champagne `#7D6544` is the accent — verified marks, borders and fills — with white on it (5.5:1); the bright `#FFE14D` fill never appears in light. Errors use rosewood `#8E4A4A`; information and links use pewter `#4F5660`.
- Highlight and correction never sit side by side at equal size. Text never sits on a highlight fill other than in on-highlight. Focus ring: sand, 2 px, 2 px offset, both themes.
- Contrast checked: dark — text 16:1, muted 7:1, highlight on ink 14.3:1, correction 6.7:1, sand 11.2:1. Light (ivory) — text 15.8:1, muted 5.0:1, champagne 4.8:1, rosewood 5.7:1, pewter 6.5:1 (white on champagne fill 5.5:1).

## Layout
- Container 1200, reading width 68 characters. Spacing from the tokens only.
- App shell: sidebar 248 (72 collapsed), top bar 72.
- Tool pages: one large paper sheet (7 of 12 columns) plus a margin column (5 of 12) for results, notes and sources. Below 900 px stack them.
- Landing sections use 128 px spacing; app pages 40 px.

## Motion
Easing `{motion.ease}`. Hover 150 ms, state change 260 ms, scene 700 ms. Motion shows cause and effect: a scan line while working, a highlighter mark when a check passes, a sheet lifting when you leave a page. No bounce, no looping decoration. Reduced motion: fades only.

## Components
Build these first and use only them: `paper-sheet`, `panel`, `field`, `button-primary`, `button-secondary`, `mark-highlight`, `mark-correction`, `margin-note`, `citation-chip`, `top-nav`, `sidebar`, plus `UploadTray`, `ScanLine`, `ScoreRing`, `EmptyState`, `ErrorState`, `Toast`. No colour, radius or font value may appear in a page file.

## Every route uses the same pattern
Landing (film) · login, register, verify, forgot, reset (form panel beside a tilted paper sheet) · dashboard · plagiarism · AI detection · humanizer · paraphraser · grammar · format check · citations · research · writing analysis · compare · scan history · 404.

## Do not
Show data the API did not return; label demos "Demo"; use Stripe, Binance or any other brand's look. The Binance file this format comes from is a structure reference only.

## Done for a page
Both themes, 390 and 1440 px, keyboard, reduced motion, loading/empty/error states, no console errors, build and tests pass, screenshots reviewed.
