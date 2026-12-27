import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { motion, AnimatePresence } from "framer-motion";
import {
  Search,
  ChevronLeft,
  ChevronRight,
  ChevronDown,
  Globe,
  MonitorSmartphone,
  AlertTriangle,
  LogIn,
  UserPlus,
  Shield,
  Brain,
  FileText,
  KeyRound,
  Upload,
  Activity as ActivityIcon,
  type LucideIcon,
} from "lucide-react";
import api from "@/services/api";
import type { AuditEntry, Paginated } from "@/types";

/* ─── Action metadata (badge colour + icon per audit action) ────────── */

const ACTION_META: Record<string, { cls: string; icon: LucideIcon }> = {
  login: { cls: "badge-success", icon: LogIn },
  register: { cls: "badge-success", icon: UserPlus },
  scan_started: { cls: "badge-neutral", icon: Shield },
  scan_completed: { cls: "badge-success", icon: Shield },
  scan_failed: { cls: "badge-danger", icon: AlertTriangle },
  login_failed: { cls: "badge-danger", icon: AlertTriangle },
  ai_detect: { cls: "badge-warning", icon: Brain },
  password_change: { cls: "badge-warning", icon: KeyRound },
  password_reset: { cls: "badge-warning", icon: KeyRound },
  email_verify: { cls: "badge-success", icon: UserPlus },
  file_upload: { cls: "badge-neutral", icon: Upload },
  document_create: { cls: "badge-neutral", icon: FileText },
};

const DEFAULT_META = { cls: "badge-neutral", icon: ActivityIcon };

/* ─── Helpers ───────────────────────────────────────────────────────── */

const fmtTime = (iso: string): string => {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "—";
  return (
    d.toLocaleDateString(undefined, { month: "short", day: "numeric" }) +
    " · " +
    d.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" })
  );
};

const fmtAction = (a: string): string =>
  a.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());

/** Compact detail line: "words: 240 · ai_score: 87.5" */
const fmtDetails = (details: Record<string, unknown>): string => {
  const entries = Object.entries(details ?? {}).slice(0, 6);
  if (entries.length === 0) return "";
  return entries
    .map(([k, v]) => `${k.replace(/_/g, " ")}: ${typeof v === "object" ? JSON.stringify(v) : String(v)}`)
    .join(" · ");
};

/* ─── Entry row (expandable → IP, user agent, details) ──────────────── */

function EntryRow({ entry, index }: { entry: AuditEntry; index: number }) {
  const [open, setOpen] = useState(false);
  const meta = ACTION_META[entry.action] ?? DEFAULT_META;
  const Icon = meta.icon;
  const detailLine = fmtDetails(entry.details);

  return (
    <motion.div
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.25, delay: Math.min(index * 0.03, 0.3) }}
      className="border-b border-surface-200/60 dark:border-white/[0.05] last:border-0"
    >
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        className="flex w-full items-center gap-3 px-4 py-3 text-left hover:bg-surface-50/70 dark:hover:bg-white/[0.02] transition-colors duration-150"
      >
        <div className={`flex h-8 w-8 flex-shrink-0 items-center justify-center rounded-lg ${meta.cls}`}>
          <Icon className="h-3.5 w-3.5" strokeWidth={2.2} />
        </div>

        <div className="min-w-0 flex-1">
          <p className="truncate text-[13px] font-semibold text-surface-900 dark:text-white">
            {fmtAction(entry.action)}
            <span className="ml-2 font-normal text-surface-400 dark:text-surface-500">
              {entry.user_email ?? "anonymous"}
            </span>
          </p>
          <p className="truncate text-[11px] text-surface-400 dark:text-surface-500">
            {fmtTime(entry.created_at)}
            {entry.resource_type && ` · ${entry.resource_type}`}
            {detailLine && ` · ${detailLine}`}
          </p>
        </div>

        {/* IP chip */}
        <span className="hidden md:inline-flex items-center gap-1 rounded-lg bg-surface-100 dark:bg-white/[0.05] px-2 py-1 text-[11px] font-medium text-surface-600 dark:text-surface-300 tabular-nums flex-shrink-0">
          <Globe className="h-3 w-3 text-surface-400" />
          {entry.ip_address ?? "—"}
        </span>

        <ChevronDown
          className={`h-4 w-4 flex-shrink-0 text-surface-400 transition-transform duration-200 ${open ? "rotate-180" : ""}`}
        />
      </button>

      {/* Expanded detail: IP + full user agent + raw details */}
      <AnimatePresence initial={false}>
        {open && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.22, ease: [0.22, 1, 0.36, 1] }}
            className="overflow-hidden"
          >
            <div className="border-t border-surface-200/60 dark:border-white/[0.06] bg-surface-50/50 dark:bg-white/[0.015] px-4 pt-3.5 pb-4 space-y-3">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div className="min-w-0">
                  <p className="text-[10px] uppercase tracking-wider text-surface-400 dark:text-surface-500">
                    Client IP
                  </p>
                  <p className="text-[13px] font-semibold text-surface-900 dark:text-white tabular-nums flex items-center gap-1.5">
                    <Globe className="h-3.5 w-3.5 text-surface-400" />
                    {entry.ip_address ?? "unknown"}
                  </p>
                </div>
                <div className="min-w-0">
                  <p className="text-[10px] uppercase tracking-wider text-surface-400 dark:text-surface-500">
                    Resource
                  </p>
                  <p className="text-[13px] font-semibold text-surface-900 dark:text-white">
                    {entry.resource_type || "—"}
                    {entry.resource_id != null ? ` #${entry.resource_id}` : ""}
                  </p>
                </div>
              </div>

              <div className="min-w-0">
                <p className="text-[10px] uppercase tracking-wider text-surface-400 dark:text-surface-500 flex items-center gap-1.5">
                  <MonitorSmartphone className="h-3 w-3" /> User agent
                </p>
                <p className="mt-1 break-all text-[11px] leading-relaxed text-surface-500 dark:text-surface-400 font-mono">
                  {entry.user_agent || "not recorded"}
                </p>
              </div>

              {detailLine && (
                <div className="min-w-0">
                  <p className="text-[10px] uppercase tracking-wider text-surface-400 dark:text-surface-500">
                    Payload
                  </p>
                  <p className="mt-1 break-words text-[11px] leading-relaxed text-surface-500 dark:text-surface-400 font-mono">
                    {detailLine}
                  </p>
                </div>
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </motion.div>
  );
}

/* ─── Panel ─────────────────────────────────────────────────────────── */

const PAGE_SIZE = 15;

export default function ActivityStream({ refreshKey = 0 }: { refreshKey?: number }) {
  const [action, setAction] = useState("");
  const [search, setSearch] = useState("");
  const [debounced, setDebounced] = useState("");
  const [page, setPage] = useState(1);

  useEffect(() => {
    const t = setTimeout(() => {
      setDebounced(search.trim());
      setPage(1);
    }, 300);
    return () => clearTimeout(t);
  }, [search]);

  useEffect(() => {
    setPage(1);
  }, [action]);

  // Action catalogue for the filter dropdown
  const { data: actionsData } = useQuery<{ actions: string[] }>({
    queryKey: ["admin-actions", refreshKey],
    queryFn: async () => (await api.get("/admin/actions/")).data,
    staleTime: 300_000,
  });

  const params = new URLSearchParams();
  if (action) params.set("action", action);
  if (debounced) params.set("search", debounced);
  params.set("page", String(page));

  const { data, isLoading, error } = useQuery<Paginated<AuditEntry>>({
    queryKey: ["admin-activity", refreshKey, action, debounced, page],
    queryFn: async () => (await api.get(`/admin/activity/?${params.toString()}`)).data,
    staleTime: 15_000,
    placeholderData: (prev) => prev,
  });

  const count = data?.count ?? 0;
  const totalPages = Math.max(1, Math.ceil(count / PAGE_SIZE));
  const rows = data?.results ?? [];
  const actions = actionsData?.actions ?? [];

  if (error) {
    return (
      <div className="lens-in flex items-center gap-3 rounded-2xl border border-red-300/60 bg-red-50/80 dark:border-red-500/30 dark:bg-red-500/10 px-5 py-4">
        <AlertTriangle className="h-4 w-4 flex-shrink-0 text-red-600 dark:text-red-400" />
        <p className="text-[13px] font-medium text-red-700 dark:text-red-300">
          Couldn&apos;t load the activity stream — admin access required.
        </p>
      </div>
    );
  }

  return (
    <motion.div
      initial={{ opacity: 0, y: 14 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4, ease: [0.22, 1, 0.36, 1] }}
      className="glass-surface glare lens-in rounded-2xl border border-surface-200/60 dark:border-white/[0.06] overflow-hidden"
    >
      {/* ── Toolbar ── */}
      <div className="flex flex-col sm:flex-row gap-3 p-4 border-b border-surface-200/60 dark:border-white/[0.06]">
        <label className="relative flex-1 min-w-0">
          <span className="sr-only">Search activity by email or IP</span>
          <Search className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-surface-400" />
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search email or IP…"
            className="w-full rounded-xl border border-surface-200 dark:border-white/[0.08] bg-white/70 dark:bg-white/[0.03]
              pl-9 pr-3 py-2 text-[13px] text-surface-900 dark:text-white placeholder:text-surface-400
              focus:outline-none focus:ring-2 focus:ring-brand-500/40 transition-shadow"
          />
        </label>

        <select
          value={action}
          onChange={(e) => setAction(e.target.value)}
          aria-label="Filter by action"
          className="rounded-xl border border-surface-200 dark:border-white/[0.08] bg-white/70 dark:bg-white/[0.03]
            px-3 py-2 text-[13px] text-surface-700 dark:text-surface-300 focus:outline-none focus:ring-2 focus:ring-brand-500/40 sm:w-48"
        >
          <option value="">All actions</option>
          {actions.map((a) => (
            <option key={a} value={a}>
              {fmtAction(a)}
            </option>
          ))}
        </select>
      </div>

      {/* ── Entries ── */}
      <div>
        {isLoading ? (
          Array.from({ length: 6 }).map((_, i) => (
            <div key={i} className="flex items-center gap-3 px-4 py-3 border-b border-surface-200/60 dark:border-white/[0.05]">
              <span className="skeleton h-8 w-8 rounded-lg flex-shrink-0" />
              <div className="flex-1 space-y-1.5">
                <span className="skeleton block h-3.5 w-1/3 rounded" />
                <span className="skeleton block h-2.5 w-1/2 rounded" />
              </div>
              <span className="skeleton hidden md:block h-6 w-24 rounded-lg" />
            </div>
          ))
        ) : rows.length === 0 ? (
          <div className="px-4 py-10 text-center">
            <p className="text-sm font-medium text-surface-700 dark:text-surface-300">No activity matches</p>
            <p className="text-xs text-surface-400 dark:text-surface-500 mt-1">
              {debounced || action ? "Try a different filter." : "Events will appear here as users act."}
            </p>
          </div>
        ) : (
          rows.map((entry, i) => <EntryRow key={entry.id} entry={entry} index={i} />)
        )}
      </div>

      {/* ── Footer / pagination ── */}
      <div className="flex items-center justify-between gap-3 px-4 py-3 border-t border-surface-200/60 dark:border-white/[0.06]">
        <p className="text-[11px] text-surface-400 dark:text-surface-500 tabular-nums">
          {isLoading ? "Loading…" : `${count.toLocaleString()} event${count === 1 ? "" : "s"}`}
          {count > 0 && ` · page ${page} of ${totalPages}`}
        </p>

        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={() => setPage((p) => Math.max(1, p - 1))}
            disabled={page <= 1 || isLoading}
            aria-label="Previous page"
            className="rounded-lg border border-surface-200 dark:border-white/[0.08] p-1.5 text-surface-500 dark:text-surface-400
              hover:bg-surface-100 dark:hover:bg-white/[0.05] disabled:opacity-40 disabled:pointer-events-none transition-colors"
          >
            <ChevronLeft className="h-4 w-4" />
          </button>
          <button
            type="button"
            onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
            disabled={page >= totalPages || isLoading}
            aria-label="Next page"
            className="rounded-lg border border-surface-200 dark:border-white/[0.08] p-1.5 text-surface-500 dark:text-surface-400
              hover:bg-surface-100 dark:hover:bg-white/[0.05] disabled:opacity-40 disabled:pointer-events-none transition-colors"
          >
            <ChevronRight className="h-4 w-4" />
          </button>
        </div>
      </div>
    </motion.div>
  );
}
