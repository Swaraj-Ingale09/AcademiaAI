import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";
import {
  Shield,
  Brain,
  PenTool,
  Sparkles,
  SpellCheck,
  FileText,
  BookOpen,
  ClipboardCheck,
  AlertTriangle,
  type LucideIcon,
} from "lucide-react";
import api from "@/services/api";
import type { FeatureUsage } from "@/types";

/* ─── Animation variants ────────────────────────────────────────────── */

const containerVariants = {
  hidden: {},
  visible: { transition: { staggerChildren: 0.05 } },
};

const itemVariants = {
  hidden: { opacity: 0, y: 12 },
  visible: {
    opacity: 1,
    y: 0,
    transition: { duration: 0.4, ease: [0.22, 1, 0.36, 1] as const },
  },
};

/* ─── Feature catalogue ─────────────────────────────────────────────── */

interface FeatureMeta {
  key: string;
  label: string;
  icon: LucideIcon;
  /** chart segment color (hex — Tailwind classes don't interpolate) */
  color: string;
  /** legend dot class */
  dot: string;
}

const FEATURES: FeatureMeta[] = [
  { key: "scans", label: "Plagiarism scans", icon: Shield, color: "#7d6544", dot: "bg-brand-600" },
  { key: "paraphrases", label: "Paraphrases", icon: PenTool, color: "#ac9673", dot: "bg-brand-400" },
  { key: "humanizes", label: "Humanizer runs", icon: Sparkles, color: "#c97b5a", dot: "bg-[#c97b5a]" },
  { key: "grammar_checks", label: "Grammar checks", icon: SpellCheck, color: "#10b981", dot: "bg-emerald-500" },
  { key: "ai_detects", label: "AI detections", icon: Brain, color: "#8b5cf6", dot: "bg-violet-500" },
  { key: "documents", label: "Documents", icon: FileText, color: "#0ea5e9", dot: "bg-sky-500" },
  { key: "citations", label: "Citations generated", icon: BookOpen, color: "#a8a296", dot: "bg-surface-400" },
  { key: "format_checks", label: "Format checks", icon: ClipboardCheck, color: "#f2b33d", dot: "bg-[#f2b33d]" },
];

/** Which features the daily chart stacks (the six with real traffic). */
const CHART_KEYS = ["scans", "ai_detects", "paraphrases", "humanizes", "grammar_checks", "documents"];

/* ─── Daily stacked bar chart (hand-rolled SVG) ─────────────────────── */

function DailyChart({ daily }: { daily: FeatureUsage["daily"] }) {
  const [hoverIdx, setHoverIdx] = useState<number | null>(null);

  const max = useMemo(() => {
    let m = 1;
    for (const day of daily) {
      const total = CHART_KEYS.reduce((s, k) => s + (day[k] ?? 0), 0);
      if (total > m) m = total;
    }
    return m;
  }, [daily]);

  if (daily.length === 0) return null;

  const W = 600;
  const H = 150;
  const barW = W / daily.length;
  const gap = Math.min(2, barW * 0.25);
  const hover = hoverIdx != null ? daily[hoverIdx] : null;
  const hoverTotal = hover ? CHART_KEYS.reduce((s, k) => s + (hover[k] ?? 0), 0) : 0;

  return (
    <div className="relative">
      {/* Hover readout */}
      <div className="mb-2 flex items-baseline justify-between gap-3 min-h-[18px]">
        {hover ? (
          <>
            <span className="text-[11px] font-semibold text-surface-700 dark:text-surface-300">
              {new Date(hover.date + "T00:00:00").toLocaleDateString(undefined, {
                month: "short",
                day: "numeric",
              })}
            </span>
            <span className="text-[11px] text-surface-400 dark:text-surface-500">
              {hoverTotal} event{hoverTotal === 1 ? "" : "s"}
            </span>
          </>
        ) : (
          <span className="text-[11px] text-surface-400 dark:text-surface-500">
            Hover a day for its breakdown
          </span>
        )}
      </div>

      <svg
        viewBox={`0 0 ${W} ${H}`}
        className="w-full h-36 sm:h-40"
        preserveAspectRatio="none"
        role="img"
        aria-label={`Daily usage for the last ${daily.length} days`}
        onMouseLeave={() => setHoverIdx(null)}
      >
        {/* baseline grid */}
        {[0.25, 0.5, 0.75, 1].map((f) => (
          <line
            key={f}
            x1={0}
            x2={W}
            y1={H - H * f}
            y2={H - H * f}
            className="stroke-surface-200 dark:stroke-white/[0.06]"
            strokeWidth={1}
            vectorEffect="non-scaling-stroke"
          />
        ))}

        {daily.map((day, i) => {
          const x = i * barW;
          let cursor = 0; // stack grows upward from baseline
          return (
            <g key={day.date} onMouseEnter={() => setHoverIdx(i)}>
              {/* invisible hit area across the full column */}
              <rect x={x} y={0} width={barW} height={H} fill="transparent" />
              {CHART_KEYS.map((k) => {
                const v = day[k] ?? 0;
                if (v <= 0) return null;
                const h = (v / max) * (H - 6);
                const y = H - cursor - h;
                cursor += h;
                const meta = FEATURES.find((f) => f.key === k)!;
                return (
                  <rect
                    key={k}
                    x={x + gap / 2}
                    y={y}
                    width={Math.max(1, barW - gap)}
                    height={h}
                    fill={meta.color}
                    opacity={hoverIdx == null || hoverIdx === i ? 1 : 0.35}
                    rx={1}
                  />
                );
              })}
              {hoverIdx === i && (
                <rect
                  x={x}
                  y={0}
                  width={barW}
                  height={H}
                  className="fill-surface-900/[0.06] dark:fill-white/[0.05]"
                />
              )}
            </g>
          );
        })}
      </svg>

      {/* Date axis: first / middle / last */}
      <div className="mt-1 flex justify-between text-[10px] text-surface-400 dark:text-surface-500">
        <span>{daily[0].date.slice(5)}</span>
        <span>{daily[Math.floor(daily.length / 2)].date.slice(5)}</span>
        <span>{daily[daily.length - 1].date.slice(5)}</span>
      </div>
    </div>
  );
}

/* ─── Panel ─────────────────────────────────────────────────────────── */

export default function FeatureUsagePanel({ refreshKey = 0 }: { refreshKey?: number }) {
  const { data, isLoading, error } = useQuery<FeatureUsage>({
    queryKey: ["admin-feature-usage", refreshKey],
    queryFn: async () => (await api.get("/admin/feature-usage/")).data,
    staleTime: 60_000,
  });

  const rows = useMemo(() => {
    const totals = data?.totals ?? {};
    return FEATURES.map((f) => ({ ...f, count: totals[f.key] ?? 0 })).sort(
      (a, b) => b.count - a.count
    );
  }, [data]);
  const max = Math.max(1, ...rows.map((r) => r.count));

  if (error) {
    return (
      <div className="lens-in flex items-center gap-3 rounded-2xl border border-red-300/60 bg-red-50/80 dark:border-red-500/30 dark:bg-red-500/10 px-5 py-4">
        <AlertTriangle className="h-4 w-4 flex-shrink-0 text-red-600 dark:text-red-400" />
        <p className="text-[13px] font-medium text-red-700 dark:text-red-300">
          Couldn&apos;t load feature usage — admin access required.
        </p>
      </div>
    );
  }

  if (isLoading) {
    return (
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {[0, 1].map((i) => (
          <div key={i} className="glass-surface rounded-2xl border border-surface-200/60 dark:border-white/[0.06] p-5 space-y-3">
            <span className="skeleton block h-3 w-1/3 rounded" />
            {Array.from({ length: 6 }).map((_, j) => (
              <span key={j} className="skeleton block h-4 w-full rounded" />
            ))}
          </div>
        ))}
      </div>
    );
  }

  return (
    <motion.div
      variants={containerVariants}
      initial="hidden"
      animate="visible"
      className="grid grid-cols-1 lg:grid-cols-2 gap-4"
    >
      {/* ── All-time totals ── */}
      <motion.section
        variants={itemVariants}
        aria-label="All-time feature totals"
        className="glass-surface glare lens-in rounded-2xl border border-surface-200/60 dark:border-white/[0.06] p-5"
      >
        <div className="flex items-center justify-between mb-4">
          <p className="stat-label">All-time usage</p>
          <span className="text-[11px] font-semibold text-surface-400 dark:text-surface-500">
            {data?.period_days}-day window below
          </span>
        </div>

        <div className="space-y-3.5">
          {rows.map((row) => {
            const Icon = row.icon;
            const pct = Math.max(row.count > 0 ? 3 : 0, Math.round((row.count / max) * 100));
            return (
              <div key={row.key} className="flex items-center gap-3">
                <div className="flex h-8 w-8 flex-shrink-0 items-center justify-center rounded-lg bg-brand-50 dark:bg-brand-500/10">
                  <Icon className="h-4 w-4 text-brand-600 dark:text-brand-400" strokeWidth={2} />
                </div>
                <div className="min-w-0 flex-1">
                  <div className="flex items-baseline justify-between gap-2">
                    <span className="truncate text-[13px] font-medium text-surface-700 dark:text-surface-300">
                      {row.label}
                    </span>
                    <span className="text-[13px] font-semibold text-surface-900 dark:text-white tabular-nums">
                      {row.count.toLocaleString()}
                    </span>
                  </div>
                  <div className="mt-1.5 h-1.5 w-full rounded-full bg-surface-100 dark:bg-surface-700/60 overflow-hidden">
                    <div
                      className="h-full rounded-full transition-[width] duration-700"
                      style={{ width: `${pct}%`, background: `linear-gradient(90deg, ${row.color}, ${row.color}bb)` }}
                    />
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </motion.section>

      {/* ── 30-day daily series ── */}
      <motion.section
        variants={itemVariants}
        aria-label="Daily usage, last 30 days"
        className="glass-surface glare lens-in rounded-2xl border border-surface-200/60 dark:border-white/[0.06] p-5 flex flex-col"
      >
        <div className="flex items-center justify-between mb-4">
          <p className="stat-label">Daily activity · last {data?.period_days ?? 30} days</p>
        </div>

        {data && data.daily.length > 0 ? (
          <DailyChart daily={data.daily} />
        ) : (
          <p className="text-sm text-surface-400 dark:text-surface-500 py-8 text-center">
            No activity recorded in this window.
          </p>
        )}

        {/* Legend */}
        <div className="mt-4 flex flex-wrap gap-x-4 gap-y-1.5 border-t border-surface-200/60 dark:border-white/[0.06] pt-3.5">
          {FEATURES.filter((f) => CHART_KEYS.includes(f.key)).map((f) => (
            <span key={f.key} className="flex items-center gap-1.5 text-[11px] text-surface-500 dark:text-surface-400">
              <span className={`h-2 w-2 rounded-full ${f.dot}`} />
              {f.label}
            </span>
          ))}
        </div>
      </motion.section>
    </motion.div>
  );
}
