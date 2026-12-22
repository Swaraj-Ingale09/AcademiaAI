import { useEffect, useState } from "react";
import { motion, AnimatePresence, useReducedMotion } from "framer-motion";

type Phase = "count" | "wipe" | "done";

/**
 * Boot sequence: the studio at dawn. A limestone ground with a blueprint
 * grid, a brass count-up, and a reading light that sweeps the mark
 * before the veil lifts.
 */
export default function Preloader() {
  const reduce = useReducedMotion();
  const [phase, setPhase] = useState<Phase>(reduce ? "done" : "count");
  const [pct, setPct] = useState(0);

  useEffect(() => {
    if (reduce) return;
    try {
      if (sessionStorage.getItem("academia-preloaded")) { setPhase("done"); return; }
    } catch { /* ignore */ }

    const start = performance.now();
    const DURATION = 1200;
    let raf = 0;
    const tick = (now: number) => {
      const p = Math.min((now - start) / DURATION, 1);
      const eased = 1 - Math.pow(1 - p, 3);
      setPct(Math.round(eased * 100));
      if (p < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    const t1 = setTimeout(() => setPhase("wipe"), 1350);
    const t2 = setTimeout(() => { setPhase("done"); try { sessionStorage.setItem("academia-preloaded", "1"); } catch {} }, 2100);
    return () => { cancelAnimationFrame(raf); clearTimeout(t1); clearTimeout(t2); };
  }, [reduce]);

  if (phase === "done") return null;

  return (
    <AnimatePresence>
      <motion.div
        key="veil"
        className="fixed inset-0 z-[100] flex flex-col items-center justify-center overflow-hidden bg-[#EFEAE1]"
        initial={{ opacity: 1 }}
        animate={{ opacity: phase === "wipe" ? 0 : 1 }}
        transition={{ duration: 0.6, ease: [0.2, 0.8, 0.2, 1], delay: phase === "wipe" ? 0.3 : 0 }}
        aria-hidden="true"
      >
        {/* blueprint grid */}
        <div
          className="absolute inset-0 opacity-70"
          style={{
            backgroundImage:
              "linear-gradient(rgba(26,25,23,0.06) 1px,transparent 1px),linear-gradient(90deg,rgba(26,25,23,0.06) 1px,transparent 1px)",
            backgroundSize: "72px 72px",
            maskImage: "radial-gradient(ellipse 70% 60% at 50% 50%, black, transparent 78%)",
            WebkitMaskImage: "radial-gradient(ellipse 70% 60% at 50% 50%, black, transparent 78%)",
          }}
        />
        {/* the daylight */}
        <div className="absolute inset-0 bg-[radial-gradient(ellipse_55%_45%_at_50%_45%,rgba(168,135,62,0.16),transparent_70%)]" />

        <motion.div
          className="relative z-10 flex flex-col items-center"
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: phase === "wipe" ? 0 : 1, y: 0 }}
          transition={{ duration: 0.7, ease: [0.2, 0.8, 0.2, 1] }}
        >
          <p className="font-mono text-[11px] tracking-[0.28em] uppercase text-[#7A746A] mb-4">Academic Integrity Workspace</p>
          <div className="relative font-display text-5xl sm:text-6xl tracking-tight text-[#1A1917]">
            Academia<span className="italic text-[#A8873E]">AI</span>
            {/* reading light sweeps the mark once */}
            {!reduce && (
              <motion.span
                className="absolute -inset-x-4 -inset-y-2 w-[2px] bg-[#A8873E] shadow-[0_0_14px_rgba(168,135,62,0.6)]"
                initial={{ left: "-8%", opacity: 0 }}
                animate={{ left: "108%", opacity: [0, 1, 1, 0] }}
                transition={{ duration: 1.3, delay: 0.35, ease: [0.45, 0, 0.2, 1] }}
              />
            )}
          </div>
          <div className="mt-8 flex items-baseline gap-2 font-mono text-[#7A746A]">
            <span className="text-3xl tabular-nums text-[#A8873E]">{String(pct).padStart(3, "0")}</span>
            <span className="text-xs tracking-widest">/ 100</span>
          </div>
          <div className="mt-4 h-px w-56 overflow-hidden bg-[#D8D1C4]">
            <div
              className="h-full origin-left transition-transform duration-150 ease-out"
              style={{ transform: `scaleX(${pct / 100})`, background: "linear-gradient(90deg,#8A6E33,#A8873E)" }}
            />
          </div>
          <p className="mt-5 font-mono text-[10px] tracking-[0.2em] uppercase text-[#9A9387]">Preparing your workspace</p>
        </motion.div>
      </motion.div>
    </AnimatePresence>
  );
}
