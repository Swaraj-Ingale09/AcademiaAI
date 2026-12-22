import { useRef } from "react";
import { motion, useMotionValueEvent, useScroll, useSpring, useTransform } from "framer-motion";

/**
 * Chamber scroll timeline: a 1px beam hairline across the top (the light
 * travelling over the page) plus a viewfinder timecode HUD in the bottom
 * corner that fades in once the hero has scrolled away.
 * Pure transform + one text-node update per frame — no layout.
 */
export default function ScrollTimeline() {
  const { scrollYProgress } = useScroll();
  const smooth = useSpring(scrollYProgress, { stiffness: 140, damping: 30, mass: 0.35 });
  const scaleX = useTransform(smooth, [0, 1], [0.004, 1]);
  // HUD hidden while the hero's own HUD is still on screen
  const hudOpacity = useTransform(smooth, [0, 0.02, 0.05], [0, 0, 1]);
  const timeRef = useRef<HTMLSpanElement>(null);
  const pctRef = useRef<HTMLSpanElement>(null);

  const fmt = (p: number) => {
    const total = 240; // 4-minute "reel" mapped to full page scroll
    const s = Math.round(p * total);
    const mm = String(Math.floor(s / 60)).padStart(2, "0");
    const ss = String(s % 60).padStart(2, "0");
    return `${mm}:${ss}`;
  };

  useMotionValueEvent(smooth, "change", (p) => {
    if (timeRef.current) timeRef.current.textContent = fmt(p);
    if (pctRef.current) pctRef.current.textContent = String(Math.round(p * 100)).padStart(3, "0");
  });

  return (
    <>
      {/* beam hairline scrubber — the light travelling over the page */}
      <div className="fixed inset-x-0 top-0 z-[60] h-px bg-[#2A2440]">
        <motion.div
          className="h-full origin-left will-change-transform"
          style={{
            scaleX,
            background: "linear-gradient(90deg,#6C4BFF 0%,#8E75FF 50%,#FFFFFF 100%)",
          }}
        />
      </div>

      {/* viewfinder HUD */}
      <motion.div
        aria-hidden="true"
        className="pointer-events-none fixed bottom-5 right-5 z-[60] hidden items-center gap-2.5 border border-[#2A2440] bg-[#14111F]/[0.88] px-3 py-1.5 font-mono text-[10px] tracking-[0.18em] text-[#9690B4] shadow-[0_10px_30px_-18px_rgba(0,0,0,0.9)] backdrop-blur-md md:flex"
        style={{ opacity: hudOpacity }}
      >
        <span className="inline-block h-1.5 w-1.5 rounded-full bg-[#6C4BFF]" />
        <span className="uppercase">Timecode</span>
        <span ref={timeRef} className="tabular-nums text-[#EFEDF7]">00:00</span>
        <span className="text-[#57526B]">/</span>
        <span ref={pctRef} className="tabular-nums text-[#8E75FF]">000</span>
      </motion.div>
    </>
  );
}
