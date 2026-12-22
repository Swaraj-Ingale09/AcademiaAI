import Lenis from "lenis";
import { gsap, ScrollTrigger, motionOK } from "./gsap";

let cleanup: (() => void) | null = null;

/**
 * Cinematic smooth scroll: Lenis drives the scroll position and hands
 * every frame to GSAP's ticker so ScrollTrigger stays in perfect sync.
 * Disabled entirely for prefers-reduced-motion.
 */
export function initSmoothScroll() {
  if (cleanup || !motionOK()) return;

  const lenis = new Lenis({
    lerp: 0.09,
    wheelMultiplier: 0.9,
    smoothWheel: true,
    syncTouch: false,
  });

  const onScroll = () => ScrollTrigger.update();
  lenis.on("scroll", onScroll);

  const raf = (time: number) => lenis.raf(time * 1000);
  gsap.ticker.add(raf);
  gsap.ticker.lagSmoothing(0);

  const onLoad = () => ScrollTrigger.refresh();
  window.addEventListener("load", onLoad);

  cleanup = () => {
    window.removeEventListener("load", onLoad);
    gsap.ticker.remove(raf);
    lenis.off("scroll", onScroll);
    lenis.destroy();
    cleanup = null;
  };
}

export function destroySmoothScroll() {
  cleanup?.();
}
