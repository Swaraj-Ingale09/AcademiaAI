import { motion } from "framer-motion";
import { cn } from "@/utils";

interface ScoreRingProps {
  score: number;
  size?: number;
  strokeWidth?: number;
  className?: string;
  showLabel?: boolean;
  label?: string;
}

function getScoreColor(score: number): { stroke: string; text: string } {
  if (score < 20) return { stroke: "#22c55e", text: "text-emerald-500" };
  if (score < 40) return { stroke: "#84cc16", text: "text-lime-500" };
  if (score < 60) return { stroke: "#eab308", text: "text-yellow-500" };
  if (score < 80) return { stroke: "#f97316", text: "text-orange-500" };
  return { stroke: "#8e4a4a", text: "text-red-500" };
}

export default function ScoreRing({
  score,
  size = 120,
  strokeWidth = 8,
  className,
  showLabel = true,
  label,
}: ScoreRingProps) {
  const radius = (size - strokeWidth) / 2;
  const circumference = radius * 2 * Math.PI;
  const offset = circumference - (score / 100) * circumference;
  const colors = getScoreColor(score);

  return (
    <div className={cn("relative inline-flex items-center justify-center", className)}>
      <svg width={size} height={size} className="-rotate-90">
        {/* Background circle */}
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke="currentColor"
          strokeWidth={strokeWidth}
          className="text-slate-200/60 dark:text-white/5"
        />
        {/* Progress circle */}
        <motion.circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke={colors.stroke}
          strokeWidth={strokeWidth}
          strokeLinecap="round"
          strokeDasharray={circumference}
          initial={{ strokeDashoffset: circumference }}
          animate={{ strokeDashoffset: offset }}
          transition={{ duration: 1.2, ease: [0.19, 1, 0.22, 1], delay: 0.3 }}
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <motion.span
          initial={{ opacity: 0, scale: 0.5 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ duration: 0.5, delay: 0.6 }}
          className={cn("text-2xl font-bold", colors.text)}
        >
          {Math.round(score)}%
        </motion.span>
        {showLabel && label && (
          <span className="text-[10px] font-medium text-slate-400 dark:text-slate-500 uppercase tracking-wider">
            {label}
          </span>
        )}
      </div>
    </div>
  );
}
