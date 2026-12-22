import { motion } from "framer-motion";
import { cn } from "@/utils";

interface ScoreRingProps {
  score: number;
  size?: number;
  strokeWidth?: number;
  className?: string;
  showLabel?: boolean;
  label?: string;
  /**
   * proof — the number means "checked / passing" (default below 50)
   * flag  — the number means a problem (default at 50+)
   */
  tone?: "proof" | "flag";
}

/**
 * DESIGN.md `ScoreRing` — one arc, one meaning. Lime when the number is
 * good, Flag orange when it is a problem. No heat-map rainbow.
 */
export default function ScoreRing({
  score,
  size = 120,
  strokeWidth = 8,
  className,
  showLabel = true,
  label,
  tone,
}: ScoreRingProps) {
  const radius = (size - strokeWidth) / 2;
  const circumference = radius * 2 * Math.PI;
  const offset = circumference - (Math.max(0, Math.min(100, score)) / 100) * circumference;
  const resolvedTone = tone ?? (score < 50 ? "proof" : "flag");

  return (
    <div className={cn("relative inline-flex items-center justify-center", className)}>
      <svg width={size} height={size} className="-rotate-90" aria-hidden="true">
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke="var(--hairline)"
          strokeWidth={strokeWidth}
        />
        <motion.circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke={resolvedTone === "proof" ? "var(--proof-text)" : "var(--flag)"}
          strokeWidth={strokeWidth}
          strokeLinecap="round"
          strokeDasharray={circumference}
          initial={{ strokeDashoffset: circumference }}
          animate={{ strokeDashoffset: offset }}
          transition={{ duration: 1.2, ease: [0.16, 1, 0.3, 1], delay: 0.2 }}
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span
          className={cn(
            "rounded-sm px-xxs font-display text-2xl tabular-nums",
            resolvedTone === "proof"
              ? "bg-[var(--proof-fill)] text-[var(--proof-text)]"
              : "text-flag"
          )}
        >
          {Math.round(score)}%
        </span>
        {showLabel && label && (
          <span className="text-label uppercase tracking-[0.14em] text-muted">{label}</span>
        )}
      </div>
    </div>
  );
}
