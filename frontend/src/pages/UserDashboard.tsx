import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { motion, AnimatePresence } from "framer-motion";
import { Link } from "react-router-dom";
import {
  Shield,
  PenTool,
  Sparkles,
  SpellCheck,
  FileText,
  ChevronRight,
  Activity as ActivityIcon,
  AlertTriangle,
  ArrowRight,
  History,
  Loader2,
} from "lucide-react";
import api from "@/services/api";
import { useAuthStore } from "@/stores/authStore";
import type { ActivityItem, UserStats } from "@/types";

/* ─── Animation variants ────────────────────────────────────────────── */

const containerVariants = {
  hidden: {},
  visible: { transition: { staggerChildren: 0.07 } },
};

const cardVariants = {
  hidden: { opacity: 0, y: 16, scale: 0.98 },
  visible: {
    opacity: 1,
    y: 0,
    scale: 1,
    transition: { duration: 0.4, ease: [0.22, 1, 0.36, 1] as const },
  },
};

/* ─── Helpers ───────────────────────────────────────────────────────── */

const KIND_META: Record<
  ActivityItem["kind"],
  { icon: React.ElementType; label: string; accent: string }
> = {
  scan: { icon: Shield, label: "Plagiarism scan", accent: "from-accent-400 to-accent-600" },
  paraphrase: { icon: PenTool, label: "Paraphrase", accent: "from-brand-400 to-brand-600" },
  humanize: { icon: Sparkles, label: "Humanizer", accent: "from-[#c97b5a] to-[#a85f42]" },
  grammar: { icon: SpellCheck, label: "Grammar check", accent: "from-emerald-400 to-emerald-600" },
  document: { icon: FileText, label: "Document", accent: "from-violet-400 to-violet-600" },
};

/** Detail keys → human labels (shared by every activity kind). */
const DETAIL_LABELS: Record<string, string> = {
  ai_generated_score: "AI-generated",
  word_count: "Words",
  sentence_count: "Sentences",
  sources_searched: "Sources searched",
  scan_duration_ms: "Scan time",
  matches_count: "Matches found",
  mode: "Mode",
  original_word_count: "Original words",
  rewritten_word_count: "Rewritten words",
  duration_ms: "Duration",
  issue_count: "Issues fixed",
  doc_type: "Type",
  format_standard: "Format",
};

const fmtDetail = (key: string, value: string | number): string => {
  if (typeof value !== "number") return value;
  if (key.endsWith("_ms")) return value >= 1000 ? `${(value / 1000).toFixed(1)}s` : `${value}ms`;
  if (key === "ai_generated_score") return `${value}%`;
  return value.toLocaleString();
};

/** Score badge tone — what this number means for this kind of activity. */
function scoreBadge(item: ActivityItem): { text: string; cls: string } | null {
  if (item.score == null) return null;
  const s = item.score;
  if (item.kind === "scan") {
    return s < 15
      ? { text: `${s}% similar`, cls: "badge-success" }
      : s < 40
        ? { text: `${s}% similar`, cls: "badge-warning" }
        : { text: `${s}% similar`, cls: "badge-danger" };
  }
  if (item.kind === "grammar") {
    return s >= 85
      ? { text: `${s} score`, cls: "badge-success" }
      : s >= 70
        ? { text: `${s} score`, cls: "badge-warning" }
        : { text: `${s} score`, cls: "badge-danger" };
  }
  if (item.kind === "document") {
    return { text: item.status, cls: item.status === "completed" ? "badge-success" : "badge-neutral" };
  }
  return { text: `${Math.round(s)}% changed`, cls: "badge-neutral" };
}

const fmtDate = (iso: string | null): string => {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "—";
  return d.toLocaleDateString(undefined, { month: "short", day: "numeric" }) +
    " · " +
    d.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" });
};

const greeting = (): string => {
  const h = new Date().getHours();
  if (h < 12) return "Good morning";
  if (h < 18) return "Good afternoon";
  return "Good evening";
};

/* ─── Quota card (progress) ─────────────────────────────────────────── */

function QuotaCard({
  label,
  used,
  total,
  unit,
  hint,
  delay,
}: {
  label: string;
  used: number;
  total: number;
  unit: string;
  hint: string;
  delay: number;
}) {
  const pct = total > 0 ? Math.min(100, Math.round((used / total) * 100)) : 0;
  const tone =
    pct >= 90 ? "from-red-500 to-rose-500" : pct >= 70 ? "from-amber-400 to-orange-500" : "from-brand-400 to-accent-500";

  return (
    <motion.div
      variants={cardVariants}
      style={{ animationDelay: `${delay}s` }}
      className="glass-surface glare lens-in rounded-2xl border border-surface-200/60 dark:border-white/[0.06] p-5 flex flex-col gap-3"
    >
      <div className="flex items-center justify-between">
        <p className="stat-label">{label}</p>
        <span className={`text-[11px] font-semibold ${pct >= 90 ? "text-red-500" : pct >= 70 ? "text-amber-500" : "text-surface-400"}`}>
          {pct}%
        </span>
      </div>
      <p className="font-display grad-text text-2xl font-bold leading-none">
        {used.toLocaleString()}
        <span className="text-base font-semibold text-surface-400 dark:text-surface-500"> / {total.toLocaleString()} {unit}</span>
      </p>
      <div className="h-1.5 w-full rounded-full bg-surface-100 dark:bg-surface-700/60 overflow-hidden">
        <div className={`h-full rounded-full bg-gradient-to-r ${tone} transition-[width] duration-700`} style={{ width: `${pct}%` }} />
      </div>
      <p className="text-[11px] text-surface-400 dark:text-surface-500">{hint}</p>
    </motion.div>
  );
}

/* ─── Feature usage bar ─────────────────────────────────────────────── */

function FeatureBar({
  label,
  count,
  max,
  icon: Icon,
  delay,
}: {
  label: string;
  count: number;
  max: number;
  icon: React.ElementType;
  delay: number;
}) {
  const pct = max > 0 ? Math.max(count > 0 ? 4 : 0, Math.round((count / max) * 100)) : 0;
  return (
    <motion.div variants={cardVariants} style={{ animationDelay: `${delay}s` }} className="flex items-center gap-3">
      <div className="flex h-8 w-8 flex-shrink-0 items-center justify-center rounded-lg bg-brand-50 dark:bg-brand-500/10">
        <Icon className="h-4 w-4 text-brand-600 dark:text-brand-400" strokeWidth={2} />
      </div>
      <div className="min-w-0 flex-1">
        <div className="flex items-baseline justify-between gap-2">
          <span className="truncate text-[13px] font-medium text-surface-700 dark:text-surface-300">{label}</span>
          <span className="text-[13px] font-semibold text-surface-900 dark:text-white">{count.toLocaleString()}</span>
        </div>
        <div className="mt-1.5 h-1.5 w-full rounded-full bg-surface-100 dark:bg-surface-700/60 overflow-hidden">
          <div className="h-full rounded-full bg-gradient-to-r from-brand-400 to-accent-500 transition-[width] duration-700" style={{ width: `${pct}%` }} />
        </div>
      </div>
    </motion.div>
  );
}

/* ─── Activity row (expandable — the per-content dropdown) ──────────── */

function ActivityRow({ item, delay }: { item: ActivityItem; delay: number }) {
  const [open, setOpen] = useState(false);
  const meta = KIND_META[item.kind];
  const Icon = meta.icon;
  const badge = scoreBadge(item);
  const entries = Object.entries(item.detail).filter(([, v]) => v !== "" && v != null);

  return (
    <motion.div variants={cardVariants} style={{ animationDelay: `${delay}s` }} className="lens-in">
      <div
        className={`glass-surface rounded-2xl border transition-colors duration-200 ${
          open ? "border-brand-300 dark:border-brand-500/40" : "border-surface-200/60 dark:border-white/[0.06]"
        }`}
      >
        <button
          type="button"
          onClick={() => setOpen((v) => !v)}
          aria-expanded={open}
          className="flex w-full items-center gap-3.5 p-4 text-left hover:bg-surface-50/70 dark:hover:bg-white/[0.02] rounded-2xl transition-colors duration-150"
        >
          <div className={`flex h-9 w-9 flex-shrink-0 items-center justify-center rounded-xl bg-gradient-to-br ${meta.accent} shadow-md`}>
            <Icon className="h-4 w-4 text-white" strokeWidth={2} />
          </div>

          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-semibold text-surface-900 dark:text-white">{item.title}</p>
            <p className="truncate text-[11px] text-surface-400 dark:text-surface-500">
              {meta.label} · {fmtDate(item.created_at)}
            </p>
          </div>

          {badge && <span className={`${badge.cls} hidden sm:inline-flex flex-shrink-0`}>{badge.text}</span>}

          <ChevronRight
            className={`h-4 w-4 flex-shrink-0 text-surface-400 transition-transform duration-200 ${open ? "rotate-90" : ""}`}
          />
        </button>

        {/* Per-content detail dropdown */}
        <AnimatePresence initial={false}>
          {open && (
            <motion.div
              initial={{ height: 0, opacity: 0 }}
              animate={{ height: "auto", opacity: 1 }}
              exit={{ height: 0, opacity: 0 }}
              transition={{ duration: 0.22, ease: [0.22, 1, 0.36, 1] }}
              className="overflow-hidden"
            >
              <div className="border-t border-surface-200/60 dark:border-white/[0.06] px-4 pt-3.5 pb-4">
                <div className="grid grid-cols-2 gap-x-4 gap-y-2.5 sm:grid-cols-3">
                  {entries.map(([key, value]) => (
                    <div key={key} className="min-w-0">
                      <p className="truncate text-[10px] uppercase tracking-wider text-surface-400 dark:text-surface-500">
                        {DETAIL_LABELS[key] ?? key.replace(/_/g, " ")}
                      </p>
                      <p className="truncate text-[13px] font-semibold text-surface-900 dark:text-white">
                        {fmtDetail(key, value)}
                      </p>
                    </div>
                  ))}
                </div>
                {item.kind === "scan" && (
                  <Link
                    to="/scan-history"
                    className="mt-3 inline-flex items-center gap-1.5 text-[12px] font-semibold text-brand-600 dark:text-brand-400 hover:underline"
                  >
                    Open full report <ArrowRight className="h-3 w-3" />
                  </Link>
                )}
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </motion.div>
  );
}

/* ─── Main ──────────────────────────────────────────────────────────── */

export default function UserDashboard() {
  const user = useAuthStore((s) => s.user);

  const { data: stats, isLoading: statsLoading } = useQuery<UserStats>({
    queryKey: ["user-stats"],
    queryFn: async () => (await api.get("/auth/stats/")).data,
    staleTime: 30_000,
  });

  const { data: activity, isLoading: activityLoading } = useQuery({
    queryKey: ["user-activity"],
    queryFn: async () => (await api.get("/auth/activity/")).data as { results: ActivityItem[] },
    staleTime: 30_000,
  });

  const items = activity?.results ?? [];
  const loading = statsLoading || activityLoading;

  const featureCounts = [
    { key: "scans", label: "Plagiarism scans", count: stats?.total_scans ?? 0 },
    { key: "rewrites", label: "Paraphrases & rewrites", count: stats?.total_rewrites ?? 0 },
    { key: "grammar", label: "Grammar checks", count: stats?.total_grammar_checks ?? 0 },
    { key: "documents", label: "Documents created", count: stats?.total_documents ?? 0 },
  ];
  const maxFeature = Math.max(1, ...featureCounts.map((f) => f.count));
  const toolsUsed = featureCounts.filter((f) => f.count > 0).length;

  const scansLeft = Math.max(0, (stats?.scans_limit ?? 0) - (stats?.scans_this_month ?? 0));

  return (
    <div className="space-y-8">
      {/* ── Folio marker ─────────────────────────────────────────────── */}
      <div className="flex items-center gap-4 lens-in">
        <span className="folio-num">01</span>
        <span className="scene-label">
          console · <b>your workspace</b>
        </span>
        <div className="hairline flex-1" />
      </div>

      {/* ── Email verification notice ─────────────────────────────────── */}
      {user && user.email_verified === false && (
        <div className="lens-in flex flex-wrap items-center gap-3 rounded-2xl border border-amber-300/60 bg-amber-50/80 dark:border-amber-500/30 dark:bg-amber-500/10 px-5 py-3.5">
          <AlertTriangle className="h-4 w-4 flex-shrink-0 text-amber-600 dark:text-amber-400" />
          <p className="flex-1 text-[13px] font-medium text-amber-800 dark:text-amber-300">
            Verify your email to unlock AI detection, humanizer and formatting tools.
          </p>
          <Link
            to="/verify-email-required"
            className="rounded-xl bg-amber-500 px-3.5 py-1.5 text-[12px] font-semibold text-white hover:bg-amber-600 transition-colors"
          >
            Verify now
          </Link>
        </div>
      )}

      {/* ── Hero ─────────────────────────────────────────────────────── */}
      <motion.div
        initial={{ opacity: 0, y: -14 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5, ease: [0.22, 1, 0.36, 1] }}
        className="lens-in relative overflow-hidden rounded-3xl bg-surface-900 dark:bg-[#0b0e18] p-8 text-white border border-white/[0.08] shadow-[0_20px_60px_-10px_rgba(125,101,68,0.35)]"
      >
        <div className="pointer-events-none absolute inset-0 overflow-hidden">
          <div className="aurora absolute inset-0 opacity-80" />
          <div className="blot absolute -top-20 -right-16 h-56 w-56 bg-gradient-to-br from-[#7d6544] to-[#55462f] opacity-40" />
          <div className="blot-slow absolute -bottom-16 -left-12 h-40 w-48 bg-gradient-to-br from-[#c97b5a] to-[#8f5638] opacity-45" />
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
          <div>
            <div className="flex flex-wrap items-center gap-2 mb-2.5">
              <span className="rounded-full bg-white/15 px-2.5 py-1 text-[11px] font-medium capitalize">
                {user?.role ?? "member"}
              </span>
              {stats?.is_premium ? (
                <span className="rounded-full bg-[#f2b33d]/25 px-2.5 py-1 text-[11px] font-semibold text-[#f7d486]">
                  Premium plan
                </span>
              ) : (
                <span className="rounded-full bg-white/10 px-2.5 py-1 text-[11px] font-medium text-white/70">
                  Free plan
                </span>
              )}
              {user?.university && (
                <span className="rounded-full bg-white/10 px-2.5 py-1 text-[11px] font-medium text-white/70">
                  {user.university}
                </span>
              )}
            </div>
            <h1 className="display font-display text-2xl lg:text-[1.75rem] font-bold tracking-tight leading-tight">
              {greeting()}, <span className="grad-text">{user?.username || "researcher"}</span>
            </h1>
            <p className="mt-1 text-sm text-white/70 font-normal">
              {toolsUsed > 0
                ? `You've used ${toolsUsed} of 4 core tools — ${scansLeft} scan${scansLeft === 1 ? "" : "s"} left this month.`
                : "Run your first check to start building your record."}
            </p>
          </div>

          <div className="flex items-center gap-3">
            <Link
              to="/scan-history"
              className="flex items-center gap-2 rounded-2xl bg-white/15 px-4 py-2.5 text-sm font-semibold hover:bg-white/25 active:scale-95 transition duration-150"
            >
              <History className="h-4 w-4" />
              History
            </Link>
            <Link
              to="/plagiarism"
              className="flex items-center gap-2 rounded-2xl bg-brand-600 px-4 py-2.5 text-sm font-semibold hover:bg-brand-500 active:scale-95 transition duration-150 shadow-glow-brand-sm"
            >
              New scan
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        </div>
      </motion.div>

      {/* ── Allowance ────────────────────────────────────────────────── */}
      <section aria-labelledby="allowance-heading">
        <div className="mb-5 lens-in">
          <div className="flex items-center gap-4 mb-3">
            <span className="folio-num">02</span>
            <span className="scene-label">
              <b>allowance</b>
            </span>
            <div className="hairline flex-1" />
          </div>
          <h2 id="allowance-heading" className="display font-display text-base font-bold text-surface-900 dark:text-white tracking-tight">
            Your quota
          </h2>
          <p className="text-xs text-surface-400 dark:text-surface-500 mt-0.5">Plan limits and storage, updated live</p>
        </div>

        <motion.div
          variants={containerVariants}
          initial="hidden"
          animate="visible"
          className="grid grid-cols-1 sm:grid-cols-2 gap-4"
        >
          <QuotaCard
            label="Scans this month"
            used={stats?.scans_this_month ?? 0}
            total={stats?.scans_limit ?? 50}
            unit="scans"
            hint={
              stats?.is_premium
                ? "Premium — unlimited scans"
                : scansLeft > 0
                  ? `${scansLeft} remaining · resets monthly`
                  : "Monthly limit reached — resets monthly"
            }
            delay={0.1}
          />
          <QuotaCard
            label="Storage used"
            used={Number((stats?.storage_used_mb ?? 0).toFixed(1))}
            total={stats?.storage_limit_mb ?? 1024}
            unit="MB"
            hint={`${(((stats?.storage_used_mb ?? 0) / (stats?.storage_limit_mb || 1024)) * 100).toFixed(1)}% of your document storage`}
            delay={0.17}
          />
        </motion.div>
      </section>

      {/* ── Feature usage ────────────────────────────────────────────── */}
      <section aria-labelledby="usage-heading">
        <div className="mb-5 lens-in">
          <div className="flex items-center gap-4 mb-3">
            <span className="folio-num">03</span>
            <span className="scene-label">
              <b>adoption</b>
            </span>
            <div className="hairline flex-1" />
          </div>
          <h2 id="usage-heading" className="display font-display text-base font-bold text-surface-900 dark:text-white tracking-tight">
            Features used
          </h2>
          <p className="text-xs text-surface-400 dark:text-surface-500 mt-0.5">
            How much you&apos;ve used each tool — {toolsUsed} of 4 in play
          </p>
        </div>

        <motion.div
          variants={containerVariants}
          initial="hidden"
          animate="visible"
          className="glass-surface glare lens-in rounded-2xl border border-surface-200/60 dark:border-white/[0.06] p-5"
        >
          {statsLoading ? (
            <div className="space-y-4">
              {[0, 1, 2, 3].map((i) => (
                <div key={i} className="flex items-center gap-3">
                  <span className="skeleton h-8 w-8 rounded-lg" />
                  <div className="flex-1 space-y-2">
                    <span className="skeleton block h-3 w-1/3 rounded" />
                    <span className="skeleton block h-1.5 w-full rounded-full" />
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <div className="space-y-4">
              {featureCounts.map((f, i) => (
                <FeatureBar
                  key={f.key}
                  label={f.label}
                  count={f.count}
                  max={maxFeature}
                  icon={[Shield, PenTool, SpellCheck, FileText][i]}
                  delay={0.1 + i * 0.06}
                />
              ))}
            </div>
          )}
        </motion.div>
      </section>

      {/* ── Activity record ──────────────────────────────────────────── */}
      <section aria-labelledby="activity-heading">
        <div className="mb-5 lens-in">
          <div className="flex items-center gap-4 mb-3">
            <span className="folio-num">04</span>
            <span className="scene-label">
              <b>record</b>
            </span>
            <div className="hairline flex-1" />
          </div>
          <div className="flex items-end justify-between gap-4">
            <div>
              <h2 id="activity-heading" className="display font-display text-base font-bold text-surface-900 dark:text-white tracking-tight">
                Recent activity
              </h2>
              <p className="text-xs text-surface-400 dark:text-surface-500 mt-0.5">
                Everything you&apos;ve run — open a row for the full result
              </p>
            </div>
            <Link
              to="/scan-history"
              className="text-[12px] font-semibold text-brand-600 dark:text-brand-400 hover:underline flex items-center gap-1 flex-shrink-0"
            >
              View all <ArrowRight className="h-3 w-3" />
            </Link>
          </div>
        </div>

        {activityLoading ? (
          <div className="space-y-3">
            {[0, 1, 2].map((i) => (
              <div key={i} className="glass-card p-4 animate-pulse flex items-center gap-3.5">
                <span className="skeleton h-9 w-9 rounded-xl" />
                <div className="flex-1 space-y-2">
                  <span className="skeleton block h-3.5 w-2/5 rounded" />
                  <span className="skeleton block h-2.5 w-2/5 rounded" />
                </div>
              </div>
            ))}
          </div>
        ) : items.length === 0 ? (
          <motion.div
            initial={{ opacity: 0, y: 14 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.4 }}
            className="glass-surface glare lens-in rounded-2xl border border-surface-200/60 dark:border-white/[0.06] p-12 flex flex-col items-center text-center"
          >
            <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-accent-50 to-accent-100 dark:from-accent-500/10 dark:to-accent-500/5 flex items-center justify-center mb-5">
              <ActivityIcon className="w-8 h-8 text-accent-500" />
            </div>
            <h3 className="display font-display text-lg font-bold text-surface-900 dark:text-white mb-2">
              Nothing here yet
            </h3>
            <p className="text-sm text-surface-500 dark:text-surface-400 max-w-xs leading-relaxed mb-6">
              Run your first plagiarism scan or grammar check — every result lands here with its full detail.
            </p>
            <Link to="/plagiarism" className="pill">
              Run your first scan
              <ArrowRight className="h-4 w-4" />
            </Link>
          </motion.div>
        ) : (
          <motion.div variants={containerVariants} initial="hidden" animate="visible" className="space-y-2.5">
            {items.slice(0, 8).map((item, i) => (
              <ActivityRow key={`${item.kind}-${item.id}`} item={item} delay={i * 0.05} />
            ))}
          </motion.div>
        )}
      </section>

      {/* Quiet loading sentinel keeps `loading` honest without blocking render */}
      {loading && <span className="sr-only" aria-live="polite"><Loader2 className="h-3 w-3 animate-spin" /> loading</span>}
    </div>
  );
}
