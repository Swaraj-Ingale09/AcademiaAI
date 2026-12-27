import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";
import {
  Search,
  ChevronLeft,
  ChevronRight,
  Mail,
  MapPin,
  AlertTriangle,
  Crown,
} from "lucide-react";
import api from "@/services/api";
import type { AdminUserRow, Paginated } from "@/types";

/* ─── Helpers ───────────────────────────────────────────────────────── */

const fmtDate = (iso: string | null | undefined): string => {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "—";
  return d.toLocaleDateString(undefined, { month: "short", day: "numeric", year: "2-digit" });
};

const STATUS_BADGE: Record<AdminUserRow["status"], string> = {
  active: "badge-success",
  unverified: "badge-warning",
  disabled: "badge-danger",
};

type RoleFilter = "" | "student" | "researcher" | "advisor";

/* ─── Table row ─────────────────────────────────────────────────────── */

function UserRow({ row, index }: { row: AdminUserRow; index: number }) {
  return (
    <motion.tr
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.25, delay: Math.min(index * 0.03, 0.3) }}
      className="border-b border-surface-200/60 dark:border-white/[0.05] last:border-0
        hover:bg-surface-50/70 dark:hover:bg-white/[0.02] transition-colors duration-150"
    >
      {/* User */}
      <td className="px-4 py-3">
        <div className="flex items-center gap-2.5 min-w-0">
          <div className="flex h-8 w-8 flex-shrink-0 items-center justify-center rounded-lg bg-brand-100 dark:bg-brand-500/20 text-brand-700 dark:text-brand-300 text-xs font-bold">
            {(row.username || row.email)[0].toUpperCase()}
          </div>
          <div className="min-w-0">
            <p className="truncate text-[13px] font-semibold text-surface-900 dark:text-white flex items-center gap-1">
              {row.username || row.email.split("@")[0]}
              {row.is_premium && <Crown className="h-3 w-3 flex-shrink-0 text-[#f2b33d]" aria-label="Premium" />}
            </p>
            <p className="truncate text-[11px] text-surface-400 dark:text-surface-500 flex items-center gap-1">
              <Mail className="h-3 w-3 flex-shrink-0" />
              {row.email}
            </p>
          </div>
        </div>
      </td>

      {/* Role / university */}
      <td className="px-4 py-3">
        <p className="text-[13px] font-medium text-surface-700 dark:text-surface-300 capitalize">{row.role}</p>
        {row.university ? (
          <p className="truncate text-[11px] text-surface-400 dark:text-surface-500 flex items-center gap-1 max-w-[160px]">
            <MapPin className="h-3 w-3 flex-shrink-0" />
            {row.university}
          </p>
        ) : (
          <p className="text-[11px] text-surface-400 dark:text-surface-500">—</p>
        )}
      </td>

      {/* Status */}
      <td className="px-4 py-3">
        <span className={STATUS_BADGE[row.status]}>{row.status}</span>
      </td>

      {/* Usage */}
      <td className="px-4 py-3">
        <p className="text-[13px] font-semibold text-surface-900 dark:text-white tabular-nums">
          {row.total_scans.toLocaleString()}
        </p>
        <p className="text-[11px] text-surface-400 dark:text-surface-500 tabular-nums">
          {row.scans_this_month}/{row.scans_limit} this month
        </p>
      </td>

      {/* Storage */}
      <td className="px-4 py-3">
        <p className="text-[13px] font-medium text-surface-700 dark:text-surface-300 tabular-nums">
          {row.storage_used_mb.toFixed(1)} MB
        </p>
      </td>

      {/* Last login */}
      <td className="px-4 py-3">
        <p className="text-[13px] text-surface-700 dark:text-surface-300 whitespace-nowrap">
          {fmtDate(row.last_login)}
        </p>
        <p className="text-[11px] text-surface-400 dark:text-surface-500 tabular-nums" title="Last seen IP">
          {row.last_ip ?? "no IP"}
        </p>
      </td>
    </motion.tr>
  );
}

/* ─── Panel ─────────────────────────────────────────────────────────── */

const PAGE_SIZE = 15;

export default function UsersTable({ refreshKey = 0 }: { refreshKey?: number }) {
  const [search, setSearch] = useState("");
  const [debounced, setDebounced] = useState("");
  const [role, setRole] = useState<RoleFilter>("");
  const [plan, setPlan] = useState("");
  const [page, setPage] = useState(1);

  // Debounce search → server query (300ms), reset to page 1 on any filter change
  useEffect(() => {
    const t = setTimeout(() => {
      setDebounced(search.trim());
      setPage(1);
    }, 300);
    return () => clearTimeout(t);
  }, [search]);

  useEffect(() => {
    setPage(1);
  }, [role, plan]);

  const params = new URLSearchParams();
  if (debounced) params.set("search", debounced);
  if (role) params.set("role", role);
  if (plan) params.set("plan", plan);
  params.set("page", String(page));

  const { data, isLoading, error } = useQuery<Paginated<AdminUserRow>>({
    queryKey: ["admin-users", refreshKey, debounced, role, plan, page],
    queryFn: async () => (await api.get(`/admin/users/?${params.toString()}`)).data,
    staleTime: 15_000,
    placeholderData: (prev) => prev, // keep the last page while the next loads
  });

  const count = data?.count ?? 0;
  const totalPages = Math.max(1, Math.ceil(count / PAGE_SIZE));
  const rows = data?.results ?? [];

  if (error) {
    return (
      <div className="lens-in flex items-center gap-3 rounded-2xl border border-red-300/60 bg-red-50/80 dark:border-red-500/30 dark:bg-red-500/10 px-5 py-4">
        <AlertTriangle className="h-4 w-4 flex-shrink-0 text-red-600 dark:text-red-400" />
        <p className="text-[13px] font-medium text-red-700 dark:text-red-300">
          Couldn&apos;t load users — admin access required.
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
          <span className="sr-only">Search users</span>
          <Search className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-surface-400" />
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search email, username, university…"
            className="w-full rounded-xl border border-surface-200 dark:border-white/[0.08] bg-white/70 dark:bg-white/[0.03]
              pl-9 pr-3 py-2 text-[13px] text-surface-900 dark:text-white placeholder:text-surface-400
              focus:outline-none focus:ring-2 focus:ring-brand-500/40 transition-shadow"
          />
        </label>

        <div className="flex gap-2">
          <select
            value={role}
            onChange={(e) => setRole(e.target.value as RoleFilter)}
            aria-label="Filter by role"
            className="rounded-xl border border-surface-200 dark:border-white/[0.08] bg-white/70 dark:bg-white/[0.03]
              px-3 py-2 text-[13px] text-surface-700 dark:text-surface-300 focus:outline-none focus:ring-2 focus:ring-brand-500/40"
          >
            <option value="">All roles</option>
            <option value="student">Students</option>
            <option value="researcher">Researchers</option>
            <option value="advisor">Advisors</option>
          </select>

          <select
            value={plan}
            onChange={(e) => setPlan(e.target.value)}
            aria-label="Filter by plan"
            className="rounded-xl border border-surface-200 dark:border-white/[0.08] bg-white/70 dark:bg-white/[0.03]
              px-3 py-2 text-[13px] text-surface-700 dark:text-surface-300 focus:outline-none focus:ring-2 focus:ring-brand-500/40"
          >
            <option value="">All plans</option>
            <option value="premium">Premium</option>
            <option value="free">Free</option>
          </select>
        </div>
      </div>

      {/* ── Table ── */}
      <div className="overflow-x-auto">
        <table className="w-full min-w-[820px] text-left">
          <thead>
            <tr className="border-b border-surface-200/60 dark:border-white/[0.06] bg-surface-50/60 dark:bg-white/[0.02]">
              {["User", "Role", "Status", "Scans", "Storage", "Last login"].map((h) => (
                <th
                  key={h}
                  className="px-4 py-2.5 text-[10px] font-semibold uppercase tracking-wider text-surface-400 dark:text-surface-500"
                >
                  {h}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {isLoading ? (
              Array.from({ length: 6 }).map((_, i) => (
                <tr key={i} className="border-b border-surface-200/60 dark:border-white/[0.05]">
                  {Array.from({ length: 6 }).map((__, j) => (
                    <td key={j} className="px-4 py-3">
                      <span className="skeleton block h-4 rounded" />
                    </td>
                  ))}
                </tr>
              ))
            ) : rows.length === 0 ? (
              <tr>
                <td colSpan={6} className="px-4 py-10 text-center">
                  <p className="text-sm font-medium text-surface-700 dark:text-surface-300">No users match</p>
                  <p className="text-xs text-surface-400 dark:text-surface-500 mt-1">
                    {debounced ? `Nothing found for “${debounced}”.` : "Try a different filter."}
                  </p>
                </td>
              </tr>
            ) : (
              rows.map((row, i) => <UserRow key={row.id} row={row} index={i} />)
            )}
          </tbody>
        </table>
      </div>

      {/* ── Footer / pagination ── */}
      <div className="flex items-center justify-between gap-3 px-4 py-3 border-t border-surface-200/60 dark:border-white/[0.06]">
        <p className="text-[11px] text-surface-400 dark:text-surface-500 tabular-nums">
          {isLoading ? "Loading…" : `${count.toLocaleString()} user${count === 1 ? "" : "s"}`}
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
