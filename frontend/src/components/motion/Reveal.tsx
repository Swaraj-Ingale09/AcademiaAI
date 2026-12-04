import { motion, useReducedMotion } from "framer-motion";
import type { ReactNode } from "react";
import { EXPO_OUT } from "@/lib/cinematic";

interface RevealProps {
  children: ReactNode;
  delay?: number;
  y?: number;
  className?: string;
  once?: boolean;
}

/** Viewport-triggered rise: y 24 → 0, expo-out. One system, no scatter. */
export default function Reveal({ children, delay = 0, y = 24, className, once = true }: RevealProps) {
  const reduce = useReducedMotion();
  return (
    <motion.div
      className={className}
      initial={{ opacity: 0, y: reduce ? 0 : y }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once, margin: "-80px" }}
      transition={{ duration: 0.7, delay, ease: EXPO_OUT }}
    >
      {children}
    </motion.div>
  );
}
