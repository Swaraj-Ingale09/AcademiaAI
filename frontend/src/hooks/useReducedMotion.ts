import { useEffect, useState } from "react";

/**
 * Respects prefers-reduced-motion while staying SSR-safe: returns false until
 * mounted, then the user's actual OS preference.
 */
export function useReducedMotion(): boolean {
  const [reduced, setReduced] = useState<boolean | undefined>(undefined);

  useEffect(() => {
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");

    const handleChange = (e: MediaQueryListEvent) => {
      setReduced(e.matches);
    };

    setReduced(mq.matches);
    mq.addEventListener("change", handleChange);

    return () => {
      mq.removeEventListener("change", handleChange);
    };
  }, []);

  return reduced === undefined ? false : reduced;
}

export default useReducedMotion;
