import { useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";
import {
  Users,
  UserPlus,
  Crown,
  ScanSearch,
  Target,
  Timer,
  Activity,
  KeyRound,
  AlertTriangle,
  TrendingUp,
  type LucideIcon,
} from "lucide-react";
import api from "@/services/api";
import type { AdminOverview } from "@/types";

/* ─── Animation variants ────────────────────────────────────────────── */

const containerVariants = {
  hidden: {},
  visible: { transition: { staggerChildren: 0.05 } },
};

const tileVariants = {
  hidden: { opacity: 0, y: 14, scale: 0.98 },
  visible: {
    opacity: 1,
    y: 0,
    scale: 1,
    transition: { duration: 0.4, ease: [0.22, 1, 0.36, 1] as const },
  },
};

/* ─── Helpers ───────────────────────────────────────────────────────── */

const fmtInt = (v: unknown, fallback = "0"): string =>
  typeof v === "number" && Number.isFinite(v) ? Math.round(v).toLocaleString() : fallback;

const fmtFixed = (v: unknown, digits: number, suffix = ""): string =>
  typeof v === "number" && Number.isFinite(v) ? `${v.toFixed(digits)}${suffix}` : "—";

/* ─── Stat tile ─────────────────────────────────────────────────────── */

interface StatTileProps {
  label: string;
  value: string;
  sub: string;
  icon: LucideIcon;
  /** Tailwind gradient classes for the icon chip */
  gradient: string;
  /** Rosewood tone for error-ish tiles */
  danger?: boolean;
  delay?: number;
}

function StatTile({ label, value, sub, icon: Icon, gradient, danger, delay = 0 }: StatTileProps) {
  return (
    <motion.div
      variants={tileVariants}
      style={{ animationDelay: `${delay}s` }}
      className="glass-surface glare lens-in rounded-2xl border border-surface-200/60 dark:border-white/[0.06]
        p-4 flex flex-col gap-2.5 transition-shadow duration-300
        hover:shadow-[0_14px_36px_rgba(125,101,68,0.14)]"
    >
      <div className="flex items-center justify-between gap-2">
        <p className="stat-label truncate">{label}</p>
        <div className={`w-8 h-8 rounded-lg bg-gradient-to-br ${gradient} flex items-center justify-center flex-shrink-0`}>
          <Icon className="w-4 h-4 text-white" strokeWidth={2} />
        </div>
      </div>
      <p
        className={`font-display text-xl font-bold leading-none ${
          danger ? "text-red-600 dark:text-red-400" : "grad-text"
        }`}
      >
        {value}
      </p>
      <p className="text-[11px] text-surface-400 dark:text-surface-500 truncate" title={sub}>
        {sub}
      </p>
    </motion.div>
  );
}

/* ─── Role distribution bar ─────────────────────────────────────────── */

const ROLE_TONES: Record<string, string> = {
  student: "from-brand-400 to-brand-600",
  researcher: "from-accent-400 to-accent-600",
  advisor: "from-[#c97b5a] to-[#a85f42]",
};

function RoleBreakdown({ byRole, delay }: { byRole: Record<string, number>; delay: number }) {
  const entries = Object.entries(byRole).filter(([, n]) => n > 0);
  const total = entries.reduce((sum, [, n]) => sum + n, 0);

  if (total === 0) return null;

  return (
    <motion.div
      variants={tileVariants}
      style={{ animationDelay: `${delay}s` }}
      className="glass-surface glare lens-in rounded-2xl border border-surface-200/60 dark:border-white/[0.06] p-4 sm:col-span-2 lg:col-span-4"
    >
      <div className="flex items-center justify-between mb-3">
        <p className="stat-label">Roles on the platform</p>
        <span className="text-[11px] font-semibold text-surface-400 dark:text-surface-500">
          {fmtInt(total)} total
        </span>
      </div>

      {/* Stacked proportion bar */}
      <div className="flex h-2.5 w-full overflow-hidden rounded-full bg-surface-100 dark:bg-surface-700/60">
        {entries.map(([role, n]) => (
          <div
            key={role}
            className={`h-full bg-gradient-to-r ${ROLE_TONES[role] ?? "from-surface-400 to-surface-500"} transition-[width] duration-700`}
            style={{ width: `${(n / total) * 100}%` }}
            title={`${role}: ${n}`}
          />
        ))}
      </div>

      <div className="mt-3 flex flex-wrap gap-x-5 gap-y-1.5">
        {entries.map(([role, n]) => (
          <span key={role} className="flex items-center gap-1.5 text-[11px] text-surface-500 dark:text-surface-400">
            <span
              className={`h-2 w-2 rounded-full bg-gradient-to-r ${ROLE_TONES[role] ?? "from-surface-400 to-surface-500"}`}
            />
            <span className="capitalize font-medium text-surface-700 dark:text-surface-300">{role}</span>
            <span className="font-semibold text-surface-900 dark:text-white">{fmtInt(n)}</span>
            <span className="text-surface-400 dark:text-surface-500">
              ({Math.round((n / total) * 100)}%)
            </span>
          </span>
        ))}
      </div>
    </motion.div>
  );
}

/* ─── Panel ─────────────────────────────────────────────────────────── */

export default function AdminOverviewPanel({ refreshKey = 0 }: { refreshKey?: number }) {
  const { data, isLoading, error } = useQuery<AdminOverview>({
    queryKey: ["admin-overview", refreshKey],
    queryFn: async () => (await api.get("/admin/overview/")).data,
    staleTime: 15_000,
  });

  if (error) {
    return (
      <div className="lens-in flex items-center gap-3 rounded-2xl border border-red-300/60 bg-red-50/80 dark:border-red-500/30 dark:bg-red-500/10 px-5 py-4">
        <AlertTriangle className="h-4 w-4 flex-shrink-0 text-red-600 dark:text-red-400" />
        <p className="text-[13px] font-medium text-red-700 dark:text-red-300">
          Couldn&apos;t load platform overview — admin access required.
        </p>
      </div>
    );
  }

  const users = data?.users;
  const scans = data?.scans;
  const activity = data?.activity;

  const tiles: Omit<StatTileProps, "delay">[] = [
    {
      label: "Total users",
      value: fmtInt(users?.total),
      sub: `${fmtInt(users?.active_30d)} active in last 30 days`,
      icon: Users,
      gradient: "from-brand-400 to-brand-600",
    },
    {
      label: "New signups",
      value: fmtInt(users?.new_30d),
      sub: `${fmtInt(users?.new_7d)} joined in last 7 days`,
      icon: UserPlus,
      gradient: "from-accent-400 to-accent-600",
    },
    {
      label: "Premium accounts",
      value: fmtInt(users?.premium),
      sub: `${fmtInt(users?.verified)} emails verified`,
      icon: Crown,
      gradient: "from-[#f2b33d] to-[#c98f2a]",
    },
    {
      label: "Total scans",
      value: fmtInt(scans?.total),
      sub: `${fmtInt(scans?.last_30d)} in the last 30 days`,
      icon: ScanSearch,
      gradient: "from-brand-500 to-brand-700",
    },
    {
      label: "Accuracy",
      value: fmtFixed(scans?.success_rate_percent, 1, "%"),
      sub: `${fmtInt(scans?.completed)} completed · ${fmtInt(scans?.failed)} failed`,
      icon: Target,
      gradient: "from-emerald-400 to-emerald-600",
    },
    {
      label: "Avg scan time",
      value: scans?.avg_duration_ms != null ? `${(scans.avg_duration_ms / 1000).toFixed(1)}s` : "—",
      sub: `${fmtFixed(scans?.avg_similarity_percent, 1, "%")} avg similarity`,
      icon: Timer,
      gradient: "from-accent-500 to-accent-700",
    },
    {
      label: "Logins (30d)",
      value: fmtInt(activity?.logins_30d),
      sub: `${fmtInt(activity?.events_30d)} audit events recorded`,
      icon: KeyRound,
      gradient: "from-brand-400 to-accent-500",
    },
    {
      label: "Error rate",
      value: fmtFixed(activity?.error_rate_percent, 2, "%"),
      sub: `${fmtFixed(activity?.scans_per_active_user, 1)} scans per active user`,
      icon: AlertTriangle,
      gradient: "from-red-500 to-rose-400",
      danger: (activity?.error_rate_percent ?? 0) > 5,
    },
  ];

  return (
    <div>
      {/* Loading skeleton */}
      {isLoading && (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
          {Array.from({ length: 8 }).map((_, i) => (
            <div key={i} className="glass-surface rounded-2xl border border-surface-200/60 dark:border-white/[0.06] p-4 space-y-3">
              <span className="skeleton block h-3 w-2/3 rounded" />
              <span className="skeleton block h-6 w-1/2 rounded" />
              <span className="skeleton block h-2.5 w-full rounded" />
            </div>
          ))}
        </div>
      )}

      {!isLoading && data && (
        <motion.div
          variants={containerVariants}
          initial="hidden"
          animate="visible"
          className="grid grid-cols-2 sm:grid-cols-4 gap-4"
        >
          {tiles.map((tile, i) => (
            <StatTile key={tile.label} {...tile} delay={0.05 + i * 0.04} />
          ))}
          <RoleBreakdown byRole={users?.by_role ?? {}} delay={0.05 + tiles.length * 0.04} />

          {/* Accuracy trend note — the "results" headline number */}
          <motion.div
            variants={tileVariants}
            style={{ animationDelay: `${0.05 + (tiles.length + 1) * 0.04}s` }}
            className="glass-surface glare lens-in rounded-2xl border border-surface-200/60 dark:border-white/[0.06]
              p-4 flex items-center gap-3 sm:col-span-2 lg:col-span-4"
          >
            <div className="w-9 h-9 rounded-xl bg-emerald-50 dark:bg-emerald-500/10 flex items-center justify-center flex-shrink-0">
              <TrendingUp className="w-4 h-4 text-emerald-600 dark:text-emerald-400" strokeWidth={2} />
            </div>
            <div className="min-w-0">
              <p className="text-[13px] font-semibold text-surface-900 dark:text-white">
                {fmtFixed(scans?.success_rate_percent, 1, "%")} of all scans returned a result
              </p>
              <p className="text-[11px] text-surface-400 dark:text-surface-500">
                Overall platform accuracy across {fmtInt(scans?.total)} scans — failures are retried
                automatically and never billed against quota.
              </p>
            </div>
            <div className="ml-auto hidden sm:flex items-center gap-1.5 flex-shrink-0">
              <Activity className="h-3.5 w-3.5 text-emerald-500" />
              <span className="text-[11px] font-semibold text-emerald-600 dark:text-emerald-400">live</span>
            </div>
          </motion.div>
        </motion.div>
      )}
    </div>
  );
}
