import { useEffect } from "react";
import Lenis from "lenis";
import "lenis/dist/lenis.css";
import { gsap } from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";

gsap.registerPlugin(ScrollTrigger);

/**
 * The motion foundation for the landing surface.
 *
 * Lenis owns smoothing, GSAP owns every scroll-linked timeline, and the two
 * are wired together so ScrollTrigger reads Lenis' position rather than the
 * raw window scroll. Framer Motion is deliberately not involved here — it
 * owns UI state only, never a scroll property.
 *
 * Reduced-motion users get no smoothing layer and no scroll scenes at all;
 * they see every element in its final state.
 */
export function useCinema() {
  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      ScrollTrigger.refresh();
      return;
    }

    const lenis = new Lenis({
      lerp: 0.09,
      smoothWheel: true,
      wheelMultiplier: 0.9,
    });

    const onScroll = () => ScrollTrigger.update();
    lenis.on("scroll", onScroll);

    const raf = (time: number) => lenis.raf(time * 1000);
    gsap.ticker.add(raf);
    gsap.ticker.lagSmoothing(0);

    const refresh = () => ScrollTrigger.refresh();
    window.addEventListener("load", refresh);
    // Fonts land after first paint and change every pinned section's height.
    document.fonts?.ready.then(refresh).catch(() => {});
    const t = window.setTimeout(refresh, 800);

    return () => {
      window.removeEventListener("load", refresh);
      window.clearTimeout(t);
      gsap.ticker.remove(raf);
      lenis.off("scroll", onScroll);
      lenis.destroy();
    };
  }, []);
}

export { gsap, ScrollTrigger };
