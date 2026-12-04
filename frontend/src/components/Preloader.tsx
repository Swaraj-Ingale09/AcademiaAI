import { useEffect, useState } from "react";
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
  const [pct, setPct] = useState(0);

  useEffect(() => {
    if (reduce) return;
    try {
      if (sessionStorage.getItem("academia-preloaded")) {
        setPhase("done");
        return;
      }
    } catch { /* sessionStorage unavailable — play the preloader */ }

    const start = performance.now();
    const DURATION = 1400;
    let raf = 0;
    const tick = (now: number) => {
      const p = Math.min((now - start) / DURATION, 1);
      const eased = 1 - Math.pow(1 - p, 3);
      setPct(Math.round(eased * 100));
      if (p < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);

    const t1 = setTimeout(() => setPhase("wipe"), 1550);
    const t2 = setTimeout(() => {
      setPhase("done");
      try { sessionStorage.setItem("academia-preloaded", "1"); } catch { /* ignore */ }
    }, 2350);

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
        className="fixed inset-0 z-[100] flex flex-col items-center justify-center overflow-hidden bg-[#0b0e18]"
        initial={{ opacity: 1 }}
        animate={{ opacity: phase === "wipe" ? 0 : 1 }}
        transition={{ duration: 0.65, ease: EXPO_OUT, delay: phase === "wipe" ? 0.35 : 0 }}
        aria-hidden="true"
      >
        {/* Diagonal aperture blades */}
        <motion.div
          className="absolute inset-0 bg-[#0b0e18]"
          style={{
            background:
              "linear-gradient(135deg, #121629 0%, #0b0e18 55%, #0e1120 100%)",
          }}
          initial={{ clipPath: "polygon(0 0, 100% 0, 100% 100%, 0 100%)" }}
          animate={
            phase === "wipe"
              ? { clipPath: "polygon(100% 0, 100% 0, 100% 100%, 100% 100%)" }
              : {}
          }
          transition={{ duration: 0.8, ease: EXPO_OUT }}
        />

        {/* Wordmark */}
        <motion.div
          className="relative z-10 flex flex-col items-center"
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: phase === "wipe" ? 0 : 1, y: 0 }}
          transition={{ duration: 0.7, ease: EXPO_OUT, delay: 0.1 }}
        >
          <span className="display text-2xl font-extrabold tracking-tight text-[#f2ede2]">
            Academia<span className="grad-text">AI</span>
          </span>

          {/* Counter */}
          <div className="mt-6 flex items-baseline gap-1 font-mono text-[#9aa2bc]">
            <span className="display text-5xl font-extrabold tabular-nums text-[#f2ede2]">
              {String(pct).padStart(3, "0")}
            </span>
            <span className="text-sm">%</span>
          </div>

          {/* Azure→gold rule */}
          <div className="mt-5 h-px w-56 overflow-hidden bg-white/10">
            <div
              className="grad-rule h-full origin-left transition-transform duration-150 ease-out"
              style={{ transform: `scaleX(${pct / 100})` }}
            />
          </div>

          <motion.p
            className="mt-4 font-mono text-[11px] tracking-widest text-[#9aa2bc]"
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
