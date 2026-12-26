import { useEffect, useRef } from "react";

/**
 * Frame-rate diagnostics — only mounted with `?perf=1` in the URL.
 * Writes straight to the DOM (zero React re-renders) so the meter
 * itself never skews what it measures.
 *
 *   http://localhost:3000/?perf=1
 */
export default function PerfOverlay() {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let raf = 0;
    let frames = 0;
    let windowStart = performance.now();
    let worst = 0;

    const tick = (t: number) => {
      const dt = t - windowStart;
      worst = Math.max(worst, dt);
      frames++;
      if (dt >= 500) {
        const fps = Math.round((frames * 1000) / dt);
        if (ref.current) {
          ref.current.textContent = `${fps} fps · worst ${worst.toFixed(0)} ms`;
          ref.current.style.color = fps >= 55 ? "#86efac" : fps >= 40 ? "#fde047" : "#fca5a5";
        }
        frames = 0;
        worst = 0;
        windowStart = t;
      }
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, []);

  return (
    <div
      ref={ref}
      className="fixed bottom-3 left-3 z-[120] rounded-md bg-black/85 px-2.5 py-1 font-mono text-[11px] tabular-nums text-lime-300"
      aria-hidden="true"
    >
      — fps
    </div>
  );
}
