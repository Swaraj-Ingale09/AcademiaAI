import { lazy, Suspense, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { motion, useReducedMotion } from "framer-motion";
import { gsap, motionOK } from "@/lib/gsap";
import { cinematic, EXPO_OUT, entranceDelay } from "@/lib/cinematic";
import Magnetic from "@/components/motion/Magnetic";

/* The scene chunk (~870 kB) is fetched at module-eval time — i.e. as soon as
   the Landing chunk executes, *before* React renders <Hero>. Downloading here
   costs nothing on the main thread, so the hero text still paints first; only
   the idle gate below defers mounting. Starting it from App.tsx instead made
   the chunk execute before Landing's first render and pushed the headline back
   ~750ms. */
const heroSceneChunk = import("@/scenes/HeroScene");
const HeroScene = lazy(() => heroSceneChunk);

const BEATS = [
  { text: "ORIGINALITY", dir: 1, start: 0.17, tone: "is-accent" },
  { text: "INTEGRITY", dir: -1, start: 0.43, tone: "is-gold" },
  { text: "PROOF", dir: 1, start: 0.69, tone: "is-clay" },
];

const SCENE_LABELS = [
  { at: 0.0, n: "01", t: "establishing — the writing desk" },
  { at: 0.3, n: "02", t: "dolly in — the evidence" },
  { at: 0.58, n: "03", t: "track — every source" },
  { at: 0.84, n: "04", t: "crane out — the whole record" },
];

const HEADLINE = ["Write boldly.", "Prove everything."];

export default function Hero() {
  const sectionRef = useRef<HTMLElement>(null);
  const headlineRef = useRef<HTMLDivElement>(null);
  const echoRef = useRef<HTMLDivElement>(null);
  const contentRef = useRef<HTMLDivElement>(null);
  const finaleRef = useRef<HTMLDivElement>(null);
  const beatRefs = useRef<(HTMLDivElement | null)[]>([]);
  const labelNRef = useRef<HTMLSpanElement>(null);
  const labelTRef = useRef<HTMLSpanElement>(null);
  const cueRef = useRef<HTMLDivElement>(null);

  const reduce = useReducedMotion();
  const [uptime, setUptime] = useState<string | null>(null);

  /* Mount the three.js scene as soon as the main thread has a breath — the
     chunk is already downloading (see module scope), so this only pays the
     init + shader-compile cost. On a cold open that lands it well *behind*
     the preloader veil, so the scene is already at full opacity the moment
     the veil lifts instead of popping in afterwards. */
  const [sceneOn, setSceneOn] = useState(false);
  useEffect(() => {
    const w = window as Window & {
      requestIdleCallback?: (cb: () => void, opts?: { timeout: number }) => number;
      cancelIdleCallback?: (id: number) => void;
    };
    if (typeof w.requestIdleCallback === "function") {
      const id = w.requestIdleCallback(() => setSceneOn(true), { timeout: 250 });
      return () => w.cancelIdleCallback?.(id);
    }
    const t = window.setTimeout(() => setSceneOn(true), 250);
    return () => window.clearTimeout(t);
  }, []);
  // 1 on first visit (preloader runs), 0 on revisit (enter immediately)
  const K = entranceDelay(1);

  /* Live backend health — honest `—` when offline */
  useEffect(() => {
    let alive = true;
    const ping = async () => {
      try {
        const res = await fetch("/api/health/", { cache: "no-store" });
        if (!res.ok) throw new Error();
        const data = await res.json().catch(() => ({}));
        if (alive) setUptime(typeof data.uptime === "number" ? `${data.uptime.toFixed(1)}%` : "operational");
      } catch {
        if (alive) setUptime(null);
      }
    };
    ping();
    const id = setInterval(ping, 30000);
    return () => { alive = false; clearInterval(id); };
  }, []);

  /* Pinned 3-act scrub timeline */
  useEffect(() => {
    const section = sectionRef.current;
    if (!section || !motionOK() || reduce) return;

    const ctx = gsap.context(() => {
      gsap.set(beatRefs.current, { x: "110vw", autoAlpha: 0 });
      gsap.set(finaleRef.current, { autoAlpha: 0, scale: 0.94 });

      const tl = gsap.timeline({
        defaults: { ease: "none" },
        scrollTrigger: {
          trigger: section,
          start: "top top",
          end: () => (window.innerWidth < 768 ? "+=170%" : "+=260%"),
          pin: true,
          // 0.7s of smoothing read as "the animation is chasing my scroll".
          // 0.4 keeps the filmic ease without the visible drag.
          scrub: 0.4,
          anticipatePin: 1,
          invalidateOnRefresh: true,
          onUpdate: (self) => {
            cinematic.progress = self.progress;
            // Film scene labels — swap DOM text directly, zero re-renders
            let active = SCENE_LABELS[0];
            for (const l of SCENE_LABELS) if (self.progress >= l.at) active = l;
            if (labelNRef.current && labelNRef.current.textContent !== active.n) {
              labelNRef.current.textContent = active.n;
              if (labelTRef.current) labelTRef.current.textContent = active.t;
            }
            if (cueRef.current) cueRef.current.style.opacity = self.progress > 0.04 ? "0" : "1";
          },
        },
      });

      /* Act 1 — headline exits, ghost echo scales away */
      tl.to(headlineRef.current, { y: -140, autoAlpha: 0, duration: 0.16, ease: "power1.in" }, 0.02);
      tl.to(echoRef.current, { scale: 1.45, autoAlpha: 0, duration: 0.2 }, 0);
      tl.to(contentRef.current, { autoAlpha: 0, duration: 0.12 }, 0.04);

      /* Act 2 — giant stroked type sweeps, each with offset ghost duplicate */
      BEATS.forEach((b, i) => {
        const el = beatRefs.current[i];
        if (!el) return;
        const dur = 0.26;
        tl.fromTo(
          el,
          { x: `${110 * b.dir}vw` },
          { x: `${-110 * b.dir}vw`, duration: dur },
          b.start
        );
        tl.fromTo(el, { autoAlpha: 0 }, { autoAlpha: 1, duration: dur * 0.16 }, b.start);
        tl.to(el, { autoAlpha: 0, duration: dur * 0.16 }, b.start + dur * 0.84);
      });

      /* Act 3 — finale settles center */
      tl.to(finaleRef.current, { autoAlpha: 1, scale: 1, duration: 0.1, ease: "power2.out" }, 0.88);
    }, section);

    return () => ctx.revert();
  }, [reduce]);

  return (
    <section
      ref={sectionRef}
      className="ink-chapter relative isolate min-h-screen overflow-hidden"
      aria-label="Hero"
    >
      {/* 3D scene behind everything — idle-deferred so the headline paints first */}
      {sceneOn && (
        <Suspense fallback={null}>
          <div className="scene-fade absolute inset-0">
            <HeroScene />
          </div>
        </Suspense>
      )}

      {/* Aurora atmosphere + morphing ink-clay pebbles */}
      <div className="pointer-events-none absolute inset-0 overflow-hidden" aria-hidden="true">
        <div className="aurora absolute inset-0 opacity-80" />
        {/* Ink pebbles — token hues at partial alpha so they sit in the
            atmosphere instead of reading as flat stickers on the glass. */}
        <div className="blot absolute right-[11%] top-[20%] h-24 w-36 bg-gradient-to-br from-[rgba(201,123,90,0.55)] to-[rgba(143,86,56,0.16)] shadow-[0_24px_60px_rgba(201,123,90,0.22)]" />
        <div className="blot-slow absolute right-[27%] top-[60%] h-14 w-20 bg-gradient-to-br from-[rgba(242,179,61,0.6)] to-[rgba(201,123,90,0.22)] shadow-[0_16px_40px_rgba(242,179,61,0.2)]" />
        <div className="blot absolute left-[6%] bottom-[14%] h-10 w-16 bg-gradient-to-br from-[rgba(61,123,255,0.5)] to-[rgba(61,123,255,0.12)] shadow-[0_16px_40px_rgba(61,123,255,0.2)]" />

        {/* Drifting manuscript glyphs */}
        {[
          { g: "§", cls: "right-[38%] top-[30%]", d: "0s", s: "text-3xl" },
          { g: "¶", cls: "right-[18%] top-[46%]", d: "2.4s", s: "text-2xl" },
          { g: "✦", cls: "right-[33%] bottom-[24%]", d: "4.1s", s: "text-xl" },
          { g: "”", cls: "left-[42%] top-[24%]", d: "1.2s", s: "text-4xl" },
          { g: "[1]", cls: "left-[52%] bottom-[30%]", d: "3.3s", s: "text-base" },
          { g: "‡", cls: "right-[44%] top-[68%]", d: "5s", s: "text-2xl" },
        ].map(({ g, cls, d, s }) => (
          <span
            key={g + d}
            className={`drift-slow absolute ${cls} ${s} font-mono text-[var(--c-muted)] opacity-25`}
            style={{ animationDelay: d }}
          >
            {g}
          </span>
        ))}
      </div>

      {/* Film scene label — top left */}
      <div className="scene-label absolute left-6 top-24 z-20 hidden md:block" aria-hidden="true">
        <span ref={labelNRef}>01</span>
        <span className="mx-1.5 opacity-40">·</span>
        <b ref={labelTRef}>establishing — the writing desk</b>
      </div>

      {/* Floating glass HUD — right rail */}
      <div className="glass-surface absolute right-6 top-24 z-20 hidden rounded-2xl px-4 py-3 lg:block" aria-hidden="true">
        <div className="flex items-center gap-2.5">
          <span className="status-pulse" />
          <span className="font-mono text-[11px] tracking-wider text-[var(--c-muted)]">
            engines · {uptime ?? "—"}
          </span>
        </div>
        <div className="mt-2 h-px w-full bg-[var(--c-border)]" />
        <div className="mt-2 font-mono text-[11px] tracking-wider text-[var(--c-muted)]">
          sources <span className="text-[var(--c-accent)]">10.4B</span> · latency{" "}
          <span className="text-[var(--c-gold)]">1.4s</span>
        </div>
      </div>

      {/* ── Phase 1: content ── */}
      <div className="relative z-10 flex min-h-screen items-center px-6 pb-24 pt-28 lg:px-12">
        <div ref={contentRef} className="mx-auto w-full max-w-[1440px]">
          {/* 800px, not `60ch`: at the display-xl cap (6.5rem) "Prove
              everything." measures ~740px, so the old 555px measure forced a
              third line and left the single-line `.echo` ghost mis-registered
              against it. Copy below keeps its own tighter measures. */}
          <div className="max-w-[800px]">
            {/* Eyebrow */}
            <motion.div
              initial={{ opacity: 0, y: 16 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 1.15 * K, duration: 0.7, ease: EXPO_OUT }}
              className="mb-7 inline-flex items-center gap-2.5 rounded-full border border-[var(--c-border)] bg-[color-mix(in_oklab,var(--c-surface)_80%,transparent)] px-4 py-1.5"
            >
              <span className="status-pulse" />
              <span className="font-mono text-[11px] tracking-wider text-[var(--c-muted)]">
                trusted by 500+ universities
              </span>
            </motion.div>

            {/* Masked line rise headline + ghost echo */}
            <div className="relative">
              <div
                ref={echoRef}
                className="echo display display-xl pointer-events-none absolute inset-x-0 bottom-0 z-0 hidden select-none lg:block"
                aria-hidden="true"
              >
                {HEADLINE[1]}
              </div>
              <h1
                ref={headlineRef}
                className="hero-title display display-xl relative z-10 font-extrabold text-[var(--c-ink)]"
              >
                {HEADLINE.map((line, i) => (
                  <span key={line} className="rise-line">
                    <span
                      className="rise-inner block"
                      style={{ animationDelay: `${(1.15 + i * 0.12) * K}s` }}
                    >
                      {i === 1 ? (
                        <>
                          Prove <span className="text-[var(--c-accent)]">everything.</span>
                        </>
                      ) : (
                        line
                      )}
                    </span>
                  </span>
                ))}
              </h1>
            </div>

            {/* Sub */}
            <motion.p
              initial={{ opacity: 0, y: 16 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 1.45 * K, duration: 0.7, ease: EXPO_OUT }}
              className="mt-6 max-w-[52ch] text-lg leading-relaxed text-[var(--c-muted)]"
            >
              Plagiarism scans, AI-content detection, human-grade rewriting, formatting
              verification, and citations — one calm, exacting workspace for academic writing.
            </motion.p>

            {/* CTAs */}
            <motion.div
              initial={{ opacity: 0, y: 16 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 1.6 * K, duration: 0.7, ease: EXPO_OUT }}
              className="mt-9 flex flex-wrap items-center gap-3"
            >
              <Magnetic>
                <Link
                  to="/register"
                  className="pill glare"
                >
                  Start for free
                  <span aria-hidden="true">→</span>
                </Link>
              </Magnetic>
              <a
                href="#tools"
                className="pill pill-ghost"
              >
                See the toolkit
              </a>
            </motion.div>

            {/* Trust row */}
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              transition={{ delay: 1.8 * K, duration: 0.7 }}
              className="mt-10 flex flex-wrap items-center gap-6 border-t border-[var(--c-border)] pt-6"
            >
              {[
                { c: "var(--c-gold)", t: "99.2% detection precision" },
                { c: "var(--c-accent)", t: "10B+ sources indexed" },
                { c: "var(--c-clay)", t: "sub-2s processing" },
              ].map(({ c, t }) => (
                <div key={t} className="flex items-center gap-2 text-[13px] text-[var(--c-muted)]">
                  <span className="h-1.5 w-1.5 rounded-full" style={{ background: c }} />
                  {t}
                </div>
              ))}
            </motion.div>
          </div>
        </div>
      </div>

      {/* Scroll cue */}
      <div
        ref={cueRef}
        className="absolute bottom-8 left-1/2 z-20 hidden -translate-x-1/2 flex-col items-center gap-2 transition-opacity duration-500 md:flex"
        aria-hidden="true"
      >
        <span className="scene-label">scroll</span>
        <div className="relative h-14 w-px overflow-hidden bg-[var(--c-border)]">
          <div className="scroll-cue-seg absolute inset-x-0 top-0 h-5 bg-gradient-to-b from-[var(--c-accent)] to-[var(--c-gold)]" />
        </div>
      </div>

      {/* ── Act 2: giant type beats (fixed inside pinned section) ── */}
      <div className="pointer-events-none absolute inset-0 z-[15] flex items-center overflow-hidden" aria-hidden="true">
        {BEATS.map((b, i) => (
          <div
            key={b.text}
            ref={(el) => { beatRefs.current[i] = el; }}
            className="absolute inset-x-0 text-center"
          >
            <span className="giant-line is-ghost absolute left-0 w-full" style={{ translate: "20px 16px" }}>
              {b.text}
            </span>
            <span className={`giant-line ${b.tone} relative block`}>{b.text}</span>
          </div>
        ))}
      </div>

      {/* ── Act 3: finale ── */}
      <div
        ref={finaleRef}
        className="pointer-events-none absolute inset-0 z-[16] flex items-center justify-center opacity-0"
        aria-hidden="true"
      >
        <div className="text-center">
          <div className="giant-line is-solid" style={{ fontSize: "clamp(2.5rem, 8vw, 7rem)" }}>
            PROOF IN EVERY LINE
          </div>
          <div className="mx-auto mt-6 h-px w-64 origin-center">
            <div className="grad-rule h-full w-full" />
          </div>
        </div>
      </div>
    </section>
  );
}
