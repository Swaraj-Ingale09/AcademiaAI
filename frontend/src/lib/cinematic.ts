/**
 * Zero-rerender scroll ↔ 3D bridge.
 * GSAP writes `progress` in ScrollTrigger onUpdate; R3F reads it in useFrame.
 * Mutable module state = no React re-renders while scrubbing (critical for 60fps).
 */
export const cinematic = {
  progress: 0,
  pointer: { x: 0, y: 0 },
};

if (typeof window !== "undefined") {
  window.addEventListener(
    "pointermove",
    (e) => {
      cinematic.pointer.x = (e.clientX / window.innerWidth) * 2 - 1;
      cinematic.pointer.y = -(e.clientY / window.innerHeight) * 2 + 1;
    },
    { passive: true }
  );
}

export const EXPO_OUT = [0.22, 1, 0.36, 1] as const;

/**
 * Gate entrance delays on the cold-open preloader.
 * First visit: full preloader timing (base seconds).
 * Revisit (session flag set): everything enters immediately.
 */
export function entranceDelay(base: number): number {
  if (typeof window === "undefined") return base;
  try {
    return sessionStorage.getItem("academia-preloaded") ? 0 : base;
  } catch {
    return base;
  }
}
