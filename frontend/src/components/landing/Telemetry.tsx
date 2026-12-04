import { useEffect, useRef, useState } from "react";
import { useInView } from "framer-motion";
import Reveal from "@/components/motion/Reveal";

const STATS = [
  { value: 10, suffix: "M+", label: "documents scanned" },
  { value: 99.2, suffix: "%", label: "detection precision", decimals: 1 },
  { value: 500, suffix: "+", label: "universities active" },
  { value: 1.4, suffix: "s", label: "median scan time", decimals: 1 },
];

function easeOutCubic(t: number) {
  return 1 - Math.pow(1 - t, 3);
}

function CountUp({ value, suffix, decimals = 0 }: { value: number; suffix: string; decimals?: number }) {
  const ref = useRef<HTMLSpanElement>(null);
  const inView = useInView(ref, { once: true, margin: "-60px" });
  const [display, setDisplay] = useState("0");

  useEffect(() => {
    if (!inView) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      setDisplay(value.toFixed(decimals));
      return;
    }
    let raf = 0;
    const start = performance.now();
    const dur = 1600;
    const tick = (now: number) => {
      const p = Math.min((now - start) / dur, 1);
      setDisplay((value * easeOutCubic(p)).toFixed(decimals));
      if (p < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [inView, value, decimals]);

  return (
    <span ref={ref}>
      {display}
      {suffix}
    </span>
  );
}

/** rAF count-up telemetry band. */
export default function Telemetry() {
  return (
    <section className="ink-chapter relative border-y border-[var(--c-border)] py-16" aria-label="Platform telemetry">
      <div className="mx-auto max-w-[1440px] px-6 lg:px-12">
        <div className="mb-8 flex items-center gap-4">
          <span className="folio-num">04</span>
          <span className="scene-label">telemetry</span>
          <div className="hairline flex-1" />
          <span className="flex items-center gap-2 font-mono text-[11px] text-[var(--c-muted)]">
            <span className="status-pulse" /> live
          </span>
        </div>

        <div className="grid gap-8 sm:grid-cols-2 lg:grid-cols-4">
          {STATS.map((s, i) => (
            <Reveal key={s.label} delay={i * 0.08}>
              <div className="flex flex-col gap-1">
                <span className="display display-md font-extrabold tabular-nums text-[var(--c-ink)]">
                  <CountUp value={s.value} suffix={s.suffix} decimals={s.decimals} />
                </span>
                <span className="text-[13px] text-[var(--c-muted)]">{s.label}</span>
              </div>
            </Reveal>
          ))}
        </div>
      </div>
    </section>
  );
}
