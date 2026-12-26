import { useEffect, useRef, useState } from "react";
import { motion, AnimatePresence, useReducedMotion } from "framer-motion";
import { EXPO_OUT } from "@/lib/cinematic";

type Phase = "count" | "wipe" | "done";

/**
 * Cold-open preloader: mono counter 00→100, then a diagonal
 * aperture wipe reveals the page. Once per session.
 */
export default function Preloader() {
  const reduce = useReducedMotion();
  const [phase, setPhase] = useState<Phase>(reduce ? "done" : "count");
  const numRef = useRef<HTMLSpanElement>(null);
  const barRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (reduce) return;
    try {
      if (sessionStorage.getItem("academia-preloaded")) {
        setPhase("done");
        return;
      }
    } catch { /* sessionStorage unavailable — play the preloader */ }

    const start = performance.now();
    const DURATION = 600;
    let raf = 0;
    const tick = (now: number) => {
      const p = Math.min((now - start) / DURATION, 1);
      const eased = 1 - Math.pow(1 - p, 3);
      // Direct DOM writes — zero React re-renders during the count
      if (numRef.current) numRef.current.textContent = String(Math.round(eased * 100)).padStart(3, "0");
      if (barRef.current) barRef.current.style.transform = `scaleX(${eased})`;
      if (p < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);

    // Wipe starts while the count is still easing out; the veil must outlast
    // both the blade slide and its own fade or the unmount cuts them short.
    const t1 = setTimeout(() => setPhase("wipe"), 700);
    const t2 = setTimeout(() => {
      setPhase("done");
      try { sessionStorage.setItem("academia-preloaded", "1"); } catch { /* ignore */ }
    }, 1250);

    return () => {
      cancelAnimationFrame(raf);
      clearTimeout(t1);
      clearTimeout(t2);
    };
  }, [reduce]);

  if (phase === "done") return null;

  return (
    <AnimatePresence>
      <motion.div
        key="veil"
        className="fixed inset-0 z-[100] flex flex-col items-center justify-center overflow-hidden bg-[var(--c-bg)]"
        initial={{ opacity: 1 }}
        animate={{ opacity: phase === "wipe" ? 0 : 1 }}
        transition={{ duration: 0.35, ease: EXPO_OUT, delay: phase === "wipe" ? 0.2 : 0 }}
        aria-hidden="true"
      >
        {/* Aperture blade — composited translateX wipe (clip-path
            animation used to repaint the full screen every frame) */}
        <motion.div
          className="absolute inset-0 bg-[var(--c-bg)]"
          style={{
            background:
              "linear-gradient(135deg, var(--c-surface) 0%, var(--c-bg) 55%, var(--c-surface-hi) 100%)",
          }}
          initial={{ x: 0 }}
          animate={{ x: phase === "wipe" ? "100%" : 0 }}
          transition={{ duration: 0.5, ease: EXPO_OUT }}
        />

        {/* Wordmark */}
        <motion.div
          className="relative z-10 flex flex-col items-center"
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: phase === "wipe" ? 0 : 1, y: 0 }}
          transition={{ duration: 0.4, ease: EXPO_OUT, delay: 0.08 }}
        >
          <span className="display text-2xl font-extrabold tracking-tight text-[var(--c-ink)]">
            Academia<span className="grad-text">AI</span>
          </span>

          {/* Counter — written directly via ref during the count */}
          <div className="mt-6 flex items-baseline gap-1 font-mono text-[var(--c-muted)]">
            <span ref={numRef} className="display text-5xl font-extrabold tabular-nums text-[var(--c-ink)]">
              000
            </span>
            <span className="text-sm">%</span>
          </div>

          {/* Champagne rule */}
          <div className="mt-5 h-px w-56 overflow-hidden bg-[var(--c-border)]">
            <div
              ref={barRef}
              className="grad-rule h-full origin-left transition-transform duration-150 ease-out"
              style={{ transform: "scaleX(0)" }}
            />
          </div>

          <motion.p
            className="mt-4 font-mono text-[11px] tracking-widest text-[var(--c-muted)]"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ delay: 0.4, duration: 0.5 }}
          >
            verifying the record
          </motion.p>
        </motion.div>
      </motion.div>
    </AnimatePresence>
  );
}
