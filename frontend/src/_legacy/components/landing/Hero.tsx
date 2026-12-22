import { Link } from "react-router-dom";
import { useRef } from "react";
import { motion, useReducedMotion, useScroll, useTransform } from "framer-motion";

const HEADLINE = ["Prove", "every", "word", "you", "write."];

const CHANNELS = [
  "Originality scanning",
  "AI-content detection",
  "Citation proof",
  "Format verification",
];

const BARS = [
  { l: "AI content", v: "2%", w: "2%" },
  { l: "Matched sources", v: "1", w: "8%" },
  { l: "Citations found", v: "14", w: "72%" },
];

/**
 * Hero — the chamber and the sheet.
 *
 * One document plane suspended in the void at rotateY -5deg, carrying real
 * thickness and a lit top edge. The headline rises through masked word
 * containers while an idle beam crosses the sheet on a slow loop until the
 * first scroll hands control over to the sweep act.
 */
export default function Hero() {
  const sectionRef = useRef<HTMLElement>(null);
  const reduce = useReducedMotion();
  const { scrollYProgress } = useScroll({ target: sectionRef, offset: ["start start", "end start"] });
  const sheetY = useTransform(scrollYProgress, [0, 1], [0, 90]);
  const copyFade = useTransform(scrollYProgress, [0, 0.55], [1, 0]);

  return (
    <section
      ref={sectionRef}
      id="stage"
      className="p-stage p-grid-bg relative min-h-[100svh] overflow-hidden"
      aria-label="AcademiaAI examination chamber"
    >
      {/* vignette — the chamber falls away at its edges */}
      <div
        className="pointer-events-none absolute inset-0 z-0"
        aria-hidden="true"
        style={{
          background:
            "radial-gradient(ellipse 80% 65% at 50% 42%, transparent 0%, rgba(10,8,19,0.55) 70%, rgba(10,8,19,0.92) 100%)",
        }}
      />

      <div className="relative z-10 mx-auto grid min-h-[100svh] max-w-[1240px] items-center gap-14 px-6 pb-24 pt-32 lg:grid-cols-12 lg:px-12">
        {/* ── Copy ── */}
        <motion.div style={{ opacity: copyFade }} className="lg:col-span-7">
          <motion.p
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ duration: 0.7, delay: 0.15 }}
            className="p-eyebrow mb-6 flex items-center gap-3"
          >
            <span className="h-px w-8 bg-[#6C4BFF]" aria-hidden="true" />
            Academic integrity workspace
          </motion.p>

          <h1 className="relative p-display text-[clamp(2.9rem,7.5vw,6rem)] leading-[0.98] tracking-[-0.03em] text-[#EFEDF7]">
            <span className="flex flex-wrap gap-x-[0.26em]">
              {HEADLINE.map((word, i) => (
                <span key={word} className="relative inline-block overflow-hidden pb-[0.1em]">
                  <motion.span
                    className="p-display block"
                    initial={reduce ? { opacity: 0 } : { y: "112%" }}
                    animate={reduce ? { opacity: 1 } : { y: "0%" }}
                    transition={{
                      duration: 0.95,
                      delay: 0.25 + i * 0.05,
                      ease: [0.16, 1, 0.3, 1],
                    }}
                  >
                    {word === "write." ? (
                      <>
                        write<span className="italic text-[#8E75FF]">.</span>
                      </>
                    ) : (
                      word
                    )}
                  </motion.span>
                </span>
              ))}
            </span>

            {/* the reading light — crosses the headline once on load */}
            {!reduce && (
              <motion.span
                className="p-scanline"
                aria-hidden="true"
                initial={{ left: "-4%", opacity: 0 }}
                animate={{ left: "104%", opacity: [0, 1, 1, 0] }}
                transition={{ duration: 1.5, delay: 0.55, ease: [0.45, 0, 0.2, 1] }}
              />
            )}
          </h1>

          <motion.p
            initial={{ opacity: 0, y: 14 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.8, delay: 0.85 }}
            className="mt-7 max-w-[46ch] text-[17px] leading-[1.65] text-[#9690B4]"
          >
            Retrieve the draft. Read it in one beam. Understand it, rewrite it,
            verify it twice — and seal a final proof you can defend.
          </motion.p>

          <motion.div
            initial={{ opacity: 0, y: 14 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.8, delay: 1 }}
            className="mt-9 flex flex-wrap items-center gap-3"
          >
            <Link to="/register" className="p-btn">
              Start proving
            </Link>
            <a href="#sweep" className="p-btn p-btn-ghost">
              Watch a scan
            </a>
          </motion.div>

          <motion.ul
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ duration: 0.9, delay: 1.2 }}
            className="mt-12 grid gap-3 border-t border-[#2A2440] pt-6 sm:grid-cols-2"
          >
            {CHANNELS.map((c) => (
              <li key={c} className="flex items-center gap-2 text-[14px] text-[#9690B4]">
                <span className="h-1.5 w-1.5 rounded-full bg-[#6C4BFF]" aria-hidden="true" />
                {c}
              </li>
            ))}
          </motion.ul>
        </motion.div>

        {/* ── The sheet, under light ── */}
        <motion.div
          style={{ y: reduce ? 0 : sheetY }}
          initial={{ opacity: 0, y: 30 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 1, delay: 0.5, ease: [0.16, 1, 0.3, 1] }}
          className="lg:col-span-5"
        >
          <div
            className="relative"
            style={{ perspective: 1600 }}
          >
            <div
              className="p-panel p-bracket relative p-6"
              style={{
                transform: reduce ? undefined : "rotateY(-5deg) translateZ(0)",
                transformStyle: "preserve-3d",
              }}
            >
              <div className="mb-4 flex items-center justify-between">
                <span className="p-tag">live report</span>
                <span className="p-mono text-[11px] text-[#FF4D6D]">Demo</span>
              </div>

              <div className="p-sheet relative p-5">
                {/* the idle beam crossing the sheet */}
                <span
                  className="p-beam"
                  style={{ top: "18%", animation: "p-sweep-y 6s linear infinite" }}
                  aria-hidden="true"
                />

                <div className="relative flex items-start justify-between gap-6">
                  <div>
                    <p className="p-mono text-[11px] text-[#57526B]">Originality scan</p>
                    <p className="p-display mt-2 text-3xl text-[#16131F]">
                      98.4% <span className="text-[#1F6B49]">original</span>
                    </p>
                  </div>
                  <div className="relative flex h-16 w-16 items-center justify-center rounded-full border-[3px] border-[#C4DCC9]">
                    <svg className="absolute inset-0 -rotate-90" viewBox="0 0 80 80" aria-hidden="true">
                      <circle
                        cx="40" cy="40" r="34" fill="none" stroke="#2FD8A0" strokeWidth="6"
                        strokeDasharray="213.6" strokeDashoffset="10" strokeLinecap="round"
                      />
                    </svg>
                    <span className="p-mono text-sm text-[#1F6B49]">A+</span>
                  </div>
                </div>

                <div className="relative mt-5 space-y-2">
                  {BARS.map((r) => (
                    <div key={r.l} className="grid grid-cols-[110px_1fr_36px] items-center gap-3">
                      <span className="p-mono text-[11px] text-[#57526B]">{r.l}</span>
                      <div className="h-1 overflow-hidden rounded-full bg-[#E7E0D2]">
                        <div
                          className="h-full rounded-full"
                          style={{ width: r.w, background: r.l === "AI content" ? "#FF4D6D" : "#2FD8A0" }}
                        />
                      </div>
                      <span className="p-mono text-right text-[11px] text-[#16131F]">{r.v}</span>
                    </div>
                  ))}
                </div>
              </div>

              <p className="p-mono mt-4 text-[11px] text-[#9690B4]">
                Demo preview — illustrative only, not a live analysis.
              </p>
            </div>
          </div>
        </motion.div>
      </div>

      {/* ── Stage HUD ── */}
      <div className="absolute bottom-6 left-6 z-20 hidden items-center gap-3 p-mono text-[11px] text-[#9690B4] md:flex">
        <span className="h-2 w-2 animate-pulse rounded-full bg-[#6C4BFF]" aria-hidden="true" />
        Chamber · 00
      </div>
      <a
        href="#sweep"
        className="absolute bottom-6 right-6 z-20 text-[11px] text-[#9690B4] underline-offset-4 transition-colors hover:text-[#EFEDF7] hover:underline"
      >
        Enter the sweep
      </a>
    </section>
  );
}
