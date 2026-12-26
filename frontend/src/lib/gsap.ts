import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";

gsap.registerPlugin(ScrollTrigger);

/* Mobile keyboards fire dozens of visual-viewport resizes while typing.
   Refreshing every ScrollTrigger (recomputing pins/scrubs) on each one is
   a major source of scroll jank on phones — ignore resizes shorter than
   20% of viewport height (the keyboard case); orientation changes still
   refresh normally. */
ScrollTrigger.config({ ignoreMobileResize: true });

export { gsap, ScrollTrigger };

/** True when the user has not asked for reduced motion. */
export const motionOK = () =>
  typeof window !== "undefined" &&
  !window.matchMedia("(prefers-reduced-motion: reduce)").matches;
