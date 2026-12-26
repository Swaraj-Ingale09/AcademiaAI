import { type ReactNode } from "react";
import { motion } from "framer-motion";
import { cn } from "@/utils";

interface GlowCardProps {
  children: ReactNode;
  className?: string;
  glowColor?: "indigo" | "purple" | "pink" | "none";
  hover?: boolean;
  delay?: number;
}

export default function GlowCard({
  children,
  className,
  glowColor = "indigo",
  hover = true,
  delay = 0,
}: GlowCardProps) {
  const glowStyles = {
    indigo: "hover:shadow-[0_20px_60px_-15px_rgba(125,101,68,0.18)] hover:border-brand-500/25",
    purple: "hover:shadow-[0_20px_60px_-15px_rgba(125,101,68,0.16)] hover:border-accent-500/25",
    pink: "hover:shadow-[0_20px_60px_-15px_rgba(236,72,153,0.15)] hover:border-pink-500/20",
    none: "",
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.5, delay, ease: [0.19, 1, 0.22, 1] }}
      className={cn(
        "glass-card",
        hover && "transition duration-500 ease-out [@media(hover:hover)]:hover:-translate-y-1",
        hover && glowStyles[glowColor],
        className
      )}
    >
      {children}
    </motion.div>
  );
}
