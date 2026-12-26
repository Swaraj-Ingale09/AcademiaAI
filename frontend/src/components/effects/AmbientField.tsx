import { useEffect, useRef } from "react";

interface AmbientFieldProps {
  className?: string;
  density?: number;
}

/**
 * Lightweight 2D canvas ambient field — rising knowledge-graph motes
 * with faint proximity links. Cheap enough for the app dashboard
 * (no WebGL), visually consistent with the hero scene.
 */
export default function AmbientField({ className = "", density = 46 }: AmbientFieldProps) {
  const ref = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = ref.current;
    if (!canvas) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;

    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    let raf = 0;
    let w = 0;
    let h = 0;
    const dpr = Math.min(window.devicePixelRatio || 1, 1.25);

    type Mote = { x: number; y: number; r: number; v: number; hue: "accent" | "signal" | "muted" };
    let motes: Mote[] = [];

    const colors = { accent: "61,123,255", signal: "242,179,61", muted: "154,162,188" };

    const resize = () => {
      const rect = canvas.getBoundingClientRect();
      w = rect.width;
      h = rect.height;
      canvas.width = w * dpr;
      canvas.height = h * dpr;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      motes = Array.from({ length: density }, () => ({
        x: Math.random() * w,
        y: Math.random() * h,
        r: 0.8 + Math.random() * 1.6,
        v: 0.08 + Math.random() * 0.22,
        hue: (["accent", "signal", "muted"] as const)[Math.floor(Math.random() * 3)],
      }));
    };

    const tick = () => {
      ctx.clearRect(0, 0, w, h);

      for (const m of motes) {
        m.y -= m.v;
        if (m.y < -4) {
          m.y = h + 4;
          m.x = Math.random() * w;
        }
        ctx.beginPath();
        ctx.arc(m.x, m.y, m.r, 0, Math.PI * 2);
        ctx.fillStyle = `rgba(${colors[m.hue]},${m.hue === "muted" ? 0.25 : 0.5})`;
        ctx.fill();
      }

      // Faint proximity links — batched into alpha buckets so the whole field
      // costs 4 stroke() calls instead of one per pair (≈1000 at density 46,
      // each of which re-sets strokeStyle and re-submits a path).
      const R2 = 90 * 90;
      const BUCKETS = 4;
      const paths: Path2D[] = Array.from({ length: BUCKETS }, () => new Path2D());
      for (let i = 0; i < motes.length; i++) {
        for (let j = i + 1; j < motes.length; j++) {
          const dx = motes[i].x - motes[j].x;
          const dy = motes[i].y - motes[j].y;
          const d2 = dx * dx + dy * dy;
          if (d2 >= R2) continue;
          const b = Math.min(BUCKETS - 1, Math.floor(((1 - d2 / R2) * BUCKETS)));
          const p = paths[b];
          p.moveTo(motes[i].x, motes[i].y);
          p.lineTo(motes[j].x, motes[j].y);
        }
      }
      ctx.lineWidth = 0.5;
      for (let b = 0; b < BUCKETS; b++) {
        if (!paths[b]) continue;
        ctx.strokeStyle = `rgba(154,152,160,${(0.1 * (b + 0.5)) / BUCKETS})`;
        ctx.stroke(paths[b]);
      }

      raf = requestAnimationFrame(tick);
    };

    const io = new IntersectionObserver(([e]) => {
      if (e.isIntersecting) {
        if (!raf) raf = requestAnimationFrame(tick);
      } else if (raf) {
        cancelAnimationFrame(raf);
        raf = 0;
      }
    });

    resize();
    io.observe(canvas);
    window.addEventListener("resize", resize);

    return () => {
      if (raf) cancelAnimationFrame(raf);
      io.disconnect();
      window.removeEventListener("resize", resize);
    };
  }, [density]);

  return <canvas ref={ref} className={className} aria-hidden="true" />;
}
