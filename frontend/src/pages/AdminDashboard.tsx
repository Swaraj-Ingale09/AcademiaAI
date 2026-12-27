import { useState, useEffect, useCallback } from "react";
import { useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";
import {
  Activity,
  Database,
  Server,
  HardDrive,
  BarChart3,
  Users,
  Clock,
  AlertTriangle,
  RefreshCw,
  Wifi,
} from "lucide-react";
import api from "@/services/api";
import SectionHeading from "@/components/admin/SectionHeading";
import AdminOverviewPanel from "@/components/admin/AdminOverviewPanel";
import FeatureUsagePanel from "@/components/admin/FeatureUsagePanel";
import UsersTable from "@/components/admin/UsersTable";
import ActivityStream from "@/components/admin/ActivityStream";

/* ─── Types (mirrors the live /api/health/ and /api/metrics/ payloads) ─ */

interface HealthResponse {
  status?: string;
  /** Live shape: nested under `checks` */
  checks?: {
    database?: string;
    redis?: string;
    disk?: { percent_free?: number; free_gb?: number; total_gb?: number; status?: string };
  };
  /** Legacy flat shape, kept so older backends still render */
  database?: string;
  redis?: string;
  disk_usage?: number;
}

interface MetricsResponse {
  total_scans?: number;
  scans_last_30_days?: number;
  active_users_30_days?: number;
  avg_scan_time_ms?: number;
  error_rate_percent?: number;
  period?: string;
}

/* ─── Helpers ───────────────────────────────────────────────────────── */

/**
 * Defensive numeric formatting.
 *
 * The API can legitimately return a partial/empty object (cold database,
 * failed request, older backend). Calling `.toLocaleString()` straight on a
 * possibly-undefined value throws and blanks the whole page, so every value
 * is funnelled through these guards instead.
 */
const fmtInt = (v: unknown, fallback = "0"): string =>
  typeof v === "number" && Number.isFinite(v) ? Math.round(v).toLocaleString() : fallback;

const fmtFixed = (v: unknown, digits: number, suffix = ""): string =>
  typeof v === "number" && Number.isFinite(v) ? `${v.toFixed(digits)}${suffix}` : "—";

/** Reads the status out of either the live nested or legacy flat shape. */
const pickStatus = (health: HealthResponse | undefined, key: "database" | "redis"): string =>
  health?.checks?.[key] ?? health?.[key] ?? "";

/** Reads disk usage percent out of either the live nested or legacy flat shape. */
const pickDiskPercent = (health: HealthResponse | undefined): number | null => {
  const nested = health?.checks?.disk?.percent_free;
  if (typeof nested === "number" && Number.isFinite(nested)) return nested;
  const legacy = health?.disk_usage;
  return typeof legacy === "number" && Number.isFinite(legacy) ? legacy : null;
};


/** Returns a Tailwind dot color class based on health string value */
const statusDot = (s: string) => {
  if (s === "ok" || s === "connected") return "bg-emerald-500";
  if (s === "degraded") return "bg-amber-500";
  if (!s) return "bg-surface-300 dark:bg-surface-600"; // unknown → neutral, not red
  return "bg-red-500";
};

/** Returns the badge class appropriate for a health string */
const statusBadge = (s: string) => {
  if (s === "ok" || s === "connected") return "badge-success";
  if (s === "degraded") return "badge-warning";
  if (!s) return "badge-neutral";
  return "badge-danger";
};

/* ─── Animation variants ────────────────────────────────────────────── */

const containerVariants = {
  hidden: {},
  visible: {
    transition: {
      staggerChildren: 0.08,
    },
  },
};

const cardVariants = {
  hidden: { opacity: 0, y: 18, scale: 0.97 },
  visible: {
    opacity: 1,
    y: 0,
    scale: 1,
    transition: { duration: 0.45, ease: [0.22, 1, 0.36, 1] },
  },
};

const heroVariants = {
  hidden: { opacity: 0, y: -16 },
  visible: {
    opacity: 1,
    y: 0,
    transition: { duration: 0.55, ease: [0.22, 1, 0.36, 1] },
  },
};

/* ─── Sub-components ────────────────────────────────────────────────── */

/** Pulse skeleton block */
const Skeleton = ({ className = "" }: { className?: string }) => (
  <span
    className={`inline-block skeleton rounded-md ${className}`}
    aria-hidden="true"
  />
);

/** Single health card */
interface HealthCardProps {
  label: string;
  rawValue: string;
  displayValue: string;
  icon: React.ElementType;
  gradient: string;
  loading: boolean;
  /** lens-in entrance stagger delay (seconds) */
  delay?: number;
}

const HealthCard = ({
  label,
  rawValue,
  displayValue,
  icon: Icon,
  gradient,
  loading,
  delay = 0,
}: HealthCardProps) => {
  const dotColor = loading ? "bg-surface-300 dark:bg-surface-600" : statusDot(rawValue.toLowerCase());
  const badgeClass = loading ? "badge-neutral" : statusBadge(rawValue.toLowerCase());

  return (
    <motion.div
      variants={cardVariants}
      style={{ animationDelay: `${delay}s` }}
      className="glass-surface glare lens-in rounded-2xl border border-surface-200/60 dark:border-white/[0.06]
        p-5 flex flex-col gap-4 transition-shadow duration-300
        hover:shadow-[0_14px_36px_rgba(125,101,68,0.16)]"
    >
      {/* Top row: icon + badge */}
      <div className="flex items-start justify-between">
        <div
          className={`w-11 h-11 rounded-2xl bg-gradient-to-br ${gradient} flex items-center justify-center shadow-md flex-shrink-0`}
        >
          <Icon className="w-5 h-5 text-white" strokeWidth={1.8} />
        </div>
        {loading ? (
          <Skeleton className="w-16 h-5" />
        ) : (
          <span className={badgeClass}>{displayValue}</span>
        )}
      </div>

      {/* Bottom row: label + status indicator */}
      <div>
        <p className="stat-label mb-1.5">{label}</p>
        <div className="flex items-center gap-2">
          <span
            className={`w-2.5 h-2.5 rounded-full flex-shrink-0 ${dotColor} ${
              !loading && (rawValue === "ok" || rawValue === "connected")
                ? "shadow-[0_0_6px_2px_rgba(16,185,129,0.4)]"
                : ""
            }`}
          />
          {loading ? (
            <Skeleton className="w-20 h-5" />
          ) : (
            <span className="text-base font-semibold text-surface-900 dark:text-white capitalize">
              {displayValue}
            </span>
          )}
        </div>
      </div>
    </motion.div>
  );
};

/** Single metric card */
interface MetricCardProps {
  label: string;
  value: string | number;
  icon: React.ElementType;
  gradient: string;
  iconBg: string;
  loading: boolean;
  /** lens-in entrance stagger delay (seconds) */
  delay?: number;
}

const MetricCard = ({
  label,
  value,
  icon: Icon,
  gradient,
  iconBg,
  loading,
  delay = 0,
}: MetricCardProps) => (
  <motion.div
    variants={cardVariants}
    style={{ animationDelay: `${delay}s` }}
    className="glass-surface glare lens-in rounded-2xl border border-surface-200/60 dark:border-white/[0.06]
      p-5 flex flex-col gap-3 transition-shadow duration-300
      hover:shadow-[0_14px_36px_rgba(125,101,68,0.14)]"
  >
    <div className="flex items-center justify-between">
      <p className="stat-label">{label}</p>
      <div
        className={`w-9 h-9 rounded-xl ${iconBg} flex items-center justify-center flex-shrink-0`}
      >
        <Icon className={`w-4 h-4 bg-clip-text ${gradient}`} strokeWidth={2} />
      </div>
    </div>

    {loading ? (
      <div className="flex flex-col gap-2">
        <Skeleton className="w-24 h-8" />
        <Skeleton className="w-16 h-3" />
      </div>
    ) : (
      <>
        <p className="font-display grad-text text-2xl font-bold leading-none">{value}</p>
        <div className="h-1 w-full rounded-full bg-surface-100 dark:bg-surface-700/60 overflow-hidden">
          <div
            className={`h-full rounded-full bg-gradient-to-r ${gradient} opacity-60`}
            style={{ width: "100%" }}
          />
        </div>
      </>
    )}
  </motion.div>
);

/* ─── Main component ────────────────────────────────────────────────── */

export default function AdminDashboard() {
  /* ── State & queries (UNCHANGED) ── */
  const [refreshKey, setRefreshKey] = useState(0);

  const refresh = useCallback(() => setRefreshKey((k) => k + 1), []);

  useEffect(() => {
    const interval = setInterval(refresh, 30000);
    return () => clearInterval(interval);
  }, [refresh]);

  const { data: health, isLoading: healthLoading } = useQuery<HealthResponse>({
    queryKey: ["health", refreshKey],
    queryFn: async () => {
      const { data } = await api.get("/health/");
      return data;
    },
    staleTime: 0,
  });

  const { data: metrics, isLoading: metricsLoading } = useQuery<MetricsResponse>({
    queryKey: ["metrics", refreshKey],
    queryFn: async () => {
      const { data } = await api.get("/metrics/");
      return data;
    },
    staleTime: 0,
  });

  /* ── Derived state ── */
  const loading = healthLoading || metricsLoading;

  /* ── Card data ── */
  const diskPercent = pickDiskPercent(health);
  const diskStatus = health?.checks?.disk?.status ?? "";

  const healthCards: Omit<HealthCardProps, "loading">[] = [
    {
      label: "System Status",
      rawValue: health?.status ?? "",
      displayValue: health?.status ?? "—",
      icon: Activity,
      gradient: "from-accent-400 to-accent-600",
    },
    {
      label: "Database",
      rawValue: pickStatus(health, "database"),
      displayValue: pickStatus(health, "database") || "—",
      icon: Database,
      gradient: "from-brand-400 to-brand-600",
    },
    {
      label: "Redis Cache",
      rawValue: pickStatus(health, "redis"),
      displayValue: pickStatus(health, "redis") || "—",
      icon: Server,
      gradient: "from-brand-500 to-brand-700",
    },
    {
      label: "Disk Usage",
      rawValue:
        diskPercent != null
          ? diskStatus || (diskPercent > 80 ? "high" : "ok")
          : "",
      displayValue: diskPercent != null ? `${Math.round(diskPercent)}%` : "—",
      icon: HardDrive,
      gradient: "from-[#c97b5a] to-[#a85f42]",
    },
  ];

  const metricCards: Omit<MetricCardProps, "loading">[] = [
    {
      label: "Total Scans",
      value: fmtInt(metrics?.total_scans),
      icon: BarChart3,
      gradient: "from-brand-400 to-brand-500",
      iconBg: "bg-brand-50 dark:bg-brand-500/10",
    },
    {
      label: "Active Users",
      value: fmtInt(metrics?.active_users_30_days),
      icon: Users,
      gradient: "from-accent-400 to-accent-600",
      iconBg: "bg-accent-50 dark:bg-accent-500/10",
    },
    {
      label: "Avg Scan Time",
      value: fmtFixed(metrics?.avg_scan_time_ms != null ? metrics.avg_scan_time_ms / 1000 : undefined, 1, "s"),
      icon: Clock,
      gradient: "from-accent-400 to-accent-600",
      iconBg: "bg-accent-50 dark:bg-accent-500/10",
    },
    {
      label: "Error Rate",
      value: fmtFixed(metrics?.error_rate_percent, 2, "%"),
      icon: AlertTriangle,
      gradient: "from-red-500 to-rose-400",
      iconBg: "bg-red-50 dark:bg-red-500/10",
    },
  ];

  /* ── Render ── */
  return (
    <div className="space-y-8">

      {/* ── Folio marker (page header) ──────────────────────────────── */}
      <div className="flex items-center gap-4 lens-in">
        <span className="folio-num">01</span>
        <span className="scene-label">
          console · <b>system monitoring</b>
        </span>
        <div className="hairline flex-1" />
      </div>

      {/* ── Hero Banner ─────────────────────────────────────────────── */}
      <motion.div
        variants={heroVariants}
        initial="hidden"
        animate="visible"
        className="lens-in relative overflow-hidden rounded-3xl
          bg-surface-900 dark:bg-[#0b0e18]
          p-8 text-white
          border border-white/[0.08]
          shadow-[0_20px_60px_-10px_rgba(125,101,68,0.35)]"
      >
        {/* Decorative — aurora mesh + morphing ink blots (azure/gold/clay) */}
        <div className="pointer-events-none absolute inset-0 overflow-hidden">
          <div className="aurora absolute inset-0 opacity-80" />
          <div className="blot absolute -top-20 -right-16 h-56 w-56 bg-gradient-to-br from-[#7d6544] to-[#55462f] opacity-40 shadow-[0_24px_60px_rgba(125,101,68,0.35)]" />
          <div className="blot-slow absolute -bottom-16 -left-12 h-40 w-48 bg-gradient-to-br from-[#c97b5a] to-[#8f5638] opacity-45 shadow-[0_20px_50px_rgba(201,123,90,0.3)]" />
          <div className="blot absolute top-1/3 left-1/2 h-24 w-32 bg-gradient-to-br from-[#907a56] to-[#7d6544] opacity-30 shadow-[0_16px_40px_rgba(125,101,68,0.3)]" />
          {/* Subtle grid overlay */}
          <div
            className="absolute inset-0 opacity-[0.06]"
            style={{
              backgroundImage:
                "linear-gradient(rgba(255,255,255,1) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,1) 1px, transparent 1px)",
              backgroundSize: "36px 36px",
            }}
          />
        </div>

        <div className="relative z-10 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-5">
          {/* Left: branding */}
          <div>
            <div className="flex items-center gap-2.5 mb-2">
              {/* Live indicator */}
              <span className="flex items-center gap-1.5 rounded-full bg-white/20 px-2.5 py-1 text-[11px] font-semibold">
                <span className="status-pulse inline-block" />
                Live
              </span>
              <span className="rounded-full bg-white/15 px-2.5 py-1 text-[11px] font-medium">
                Auto‑refresh 30s
              </span>
            </div>
            <h1 className="display font-display text-2xl lg:text-[1.75rem] font-bold tracking-tight leading-tight">
              System <span className="grad-text">Monitoring</span>
            </h1>
            <p className="mt-1 text-sm text-white/70 font-normal">
              Real-time health &amp; performance metrics for AcademiaAI
            </p>
          </div>

          {/* Right: actions */}
          <div className="flex items-center gap-3">
            <div className="hidden sm:flex items-center gap-2 rounded-2xl bg-white/15 px-4 py-2.5">
              <Wifi className="h-4 w-4 text-white/80" />
              <span className="text-[13px] font-medium text-white/90">Connected</span>
            </div>
            <button
              onClick={refresh}
              disabled={loading}
              className="flex items-center gap-2 rounded-2xl bg-white/15 px-4 py-2.5
                text-sm font-semibold
                hover:bg-white/25 active:scale-95
                transition duration-150
                disabled:opacity-50 disabled:pointer-events-none"
              aria-label="Refresh dashboard data"
            >
              <RefreshCw
                className={`h-4 w-4 ${loading ? "animate-spin" : ""}`}
              />
              <span>Refresh</span>
            </button>
          </div>
        </div>
      </motion.div>

      {/* ── System Health ────────────────────────────────────────────── */}
      <section aria-labelledby="health-heading">
        <SectionHeading
          folio="02"
          scene="infrastructure"
          title="System Health"
          subtitle="Live service status and infrastructure health checks"
          delay={0.1}
        />
        <motion.div
          variants={containerVariants}
          initial="hidden"
          animate="visible"
          className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4"
        >
          {healthCards.map((card, i) => (
            <HealthCard
              key={card.label}
              {...card}
              loading={loading}
              delay={0.18 + i * 0.07}
            />
          ))}
        </motion.div>
      </section>

      {/* ── Performance Metrics ──────────────────────────────────────── */}
      <section aria-labelledby="metrics-heading">
        <SectionHeading
          folio="03"
          scene="telemetry"
          title="Performance Metrics"
          subtitle="Aggregated scan activity and system performance indicators"
          delay={0.16}
        />
        <motion.div
          variants={containerVariants}
          initial="hidden"
          animate="visible"
          className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4"
        >
          {metricCards.map((card, i) => (
            <MetricCard
              key={card.label}
              {...card}
              loading={loading}
              delay={0.24 + i * 0.07}
            />
          ))}
        </motion.div>
      </section>

      {/* ── Platform Overview (KPIs) ──────────────────────────────────── */}
      <section aria-labelledby="overview-heading">
        <SectionHeading
          folio="04"
          scene="platform"
          title="Platform Overview"
          subtitle="Users, scans, accuracy and audit activity — all-time and last 30 days"
          delay={0.2}
        />
        <AdminOverviewPanel refreshKey={refreshKey} />
      </section>

      {/* ── Feature Adoption ──────────────────────────────────────────── */}
      <section aria-labelledby="adoption-heading">
        <SectionHeading
          folio="05"
          scene="adoption"
          title="Feature Usage"
          subtitle="Which tools people actually run — all-time totals and the daily trend"
          delay={0.1}
        />
        <FeatureUsagePanel refreshKey={refreshKey} />
      </section>

      {/* ── User roster ───────────────────────────────────────────────── */}
      <section aria-labelledby="users-heading">
        <SectionHeading
          folio="06"
          scene="roster"
          title="Users"
          subtitle="Every account with usage, quota, verification status and last IP"
          delay={0.1}
        />
        <UsersTable refreshKey={refreshKey} />
      </section>

      {/* ── Audit stream ──────────────────────────────────────────────── */}
      <section aria-labelledby="activity-heading">
        <SectionHeading
          folio="07"
          scene="audit"
          title="Activity Stream"
          subtitle="Logins, scans and feature runs with client IP and user agent"
          delay={0.1}
        />
        <ActivityStream refreshKey={refreshKey} />
      </section>

    </div>
  );
}
