import { motion, AnimatePresence } from "framer-motion";
import { useDownloadReport, usePlagiarismHistory } from "@/hooks/usePlagiarism";
import {
  History,
  FileText,
  Download,
  Loader2,
  Clock,
  AlertTriangle,
  Shield,
} from "lucide-react";
import { Link } from "react-router-dom";

interface ScanHistoryItem {
  scan_id: string;
  document_name: string;
  overall_score: number;
  ai_generated_score: number;
  word_count: number;
  sources_searched: number;
  matches_count: number;
  created_at: string;
  status: string;
}

/** Framer-motion stagger variants */
const listVariants = {
  hidden: {},
  visible: {
    transition: {
      staggerChildren: 0.06,
    },
  },
};

const itemVariants = {
  hidden: { opacity: 0, y: 14 },
  visible: { opacity: 1, y: 0, transition: { duration: 0.35, ease: [0.19, 1, 0.22, 1] } },
};

export default function ScanHistory() {
  const { data: history, isLoading } = usePlagiarismHistory();

  const downloadMutation = useDownloadReport();

  return (
    <div className="space-y-5">
      {/* ── Page Header ── */}
      <motion.div
        initial={{ opacity: 0, y: 16 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.4 }}
        className="lens-in"
      >
        {/* Folio marker row */}
        <div className="flex items-center gap-4 mb-4">
          <span className="folio-num">01</span>
          <span className="scene-label">
            archive · <b>scan history</b>
          </span>
          <div className="hairline flex-1" />
        </div>

        <div className="flex items-center gap-4">
          <div className="tool-icon-wrap bg-gradient-to-br from-brand-400 to-brand-600 shadow-lg shadow-brand-500/25">
            <History className="w-5 h-5 text-white" />
          </div>
          <div>
            <h1 className="page-title display font-display">Scan History</h1>
            <p className="page-subtitle">All your previous plagiarism scan results</p>
          </div>
        </div>
      </motion.div>

      {/* ── Loading Skeletons ── */}
      {isLoading && (
        <div className="space-y-3">
          {Array.from({ length: 4 }).map((_, i) => (
            <div
              key={i}
              className="lens-in"
              style={{ animationDelay: `${i * 0.07}s` }}
            >
              <div className="glass-card p-5 animate-pulse">
                <div className="flex items-center gap-4">
                  {/* Icon placeholder */}
                  <div className="skeleton w-12 h-12 rounded-2xl flex-shrink-0" />
                  {/* Text lines */}
                  <div className="flex-1 space-y-2.5">
                    <div className="skeleton h-4 rounded w-2/5" />
                    <div className="skeleton h-3 rounded w-3/5" />
                  </div>
                  {/* Right side */}
                  <div className="flex flex-col items-end gap-2 flex-shrink-0">
                    <div className="skeleton h-6 rounded w-16" />
                    <div className="skeleton h-8 rounded-xl w-28" />
                  </div>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* ── Empty State ── */}
      {!isLoading && (!history || history.length === 0) && (
        <motion.div
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4 }}
          className="glass-surface glare lens-in rounded-2xl border border-surface-200/60 dark:border-white/[0.06] p-12 flex flex-col items-center text-center"
        >
          <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-accent-50 to-accent-100 dark:from-accent-500/10 dark:to-accent-500/5 flex items-center justify-center mb-5 shadow-inner">
            <Shield className="w-8 h-8 text-accent-500" />
          </div>
          <h3 className="display font-display text-lg font-bold text-surface-900 dark:text-white mb-2">
            No scans yet
          </h3>
          <p className="text-sm text-surface-500 dark:text-surface-400 max-w-xs leading-relaxed mb-6">
            Run your first plagiarism check to see results and history here.
          </p>
          <Link
            to="/plagiarism"
            className="pill"
          >
            <Shield className="w-4 h-4" />
            Start First Scan
          </Link>
        </motion.div>
      )}

      {/* ── History List ── */}
      {!isLoading && history && history.length > 0 && (
        <motion.div
          variants={listVariants}
          initial="hidden"
          animate="visible"
          className="space-y-3"
        >
          <AnimatePresence>
            {history.map((scan: ScanHistoryItem, idx: number) => (
              <motion.div
                key={scan.scan_id}
                variants={itemVariants}
                style={{ animationDelay: `${0.1 + idx * 0.06}s` }}
                className="glass-surface glare lens-in rounded-2xl border border-surface-200/60 dark:border-white/[0.06] p-5
                  transition-shadow duration-300 hover:shadow-[0_14px_36px_rgba(201,169,106,0.14)]"
              >
                <div className="flex items-center gap-4">
                  {/* ── Left: Icon + Info ── */}
                  <div className="flex-shrink-0 w-11 h-11 rounded-xl bg-gradient-to-br from-brand-400 to-brand-600 flex items-center justify-center shadow-md shadow-brand-500/25">
                    <FileText className="w-5 h-5 text-white" />
                  </div>

                  <div className="flex-1 min-w-0">
                    {/* Name + Status badge */}
                    <div className="flex items-center gap-2.5 flex-wrap">
                      <h3 className="font-bold text-surface-900 dark:text-white truncate text-[15px]">
                        {scan.document_name || "Untitled Scan"}
                      </h3>
                      <span
                        className={
                          scan.status === "completed"
                            ? "badge-success"
                            : scan.status === "failed"
                            ? "badge-danger"
                            : "badge-warning"
                        }
                      >
                        {scan.status}
                      </span>
                    </div>

                    {/* Meta row */}
                    <div className="flex items-center flex-wrap gap-x-4 gap-y-1 mt-1.5 text-xs text-surface-400 dark:text-surface-500">
                      <span className="flex items-center gap-1">
                        <Clock className="w-3 h-3" />
                        {new Date(scan.created_at).toLocaleDateString(undefined, {
                          year: "numeric",
                          month: "short",
                          day: "numeric",
                        })}
                      </span>
                      <span>{scan.word_count?.toLocaleString() ?? "—"} words</span>
                      <span>{scan.sources_searched ?? 0} sources</span>
                      {scan.matches_count > 0 && (
                        <span className="flex items-center gap-1 text-amber-500 font-medium">
                          <AlertTriangle className="w-3 h-3" />
                          {scan.matches_count} matches
                        </span>
                      )}
                    </div>
                  </div>

                  {/* ── Right: Score + Download ── */}
                  <div className="flex-shrink-0 flex flex-col items-end gap-2.5">
                    {/* Similarity % */}
                    <div className="text-right">
                      <p className="display font-display grad-text text-2xl font-bold leading-none tabular-nums">
                        {scan.overall_score != null
                          ? `${scan.overall_score.toFixed(1)}`
                          : "—"}
                        {scan.overall_score != null && (
                          <span className="text-sm font-semibold text-surface-400 ml-0.5">%</span>
                        )}
                      </p>
                      <p className="section-label mt-1">Similarity</p>
                    </div>

                    {/* Download PDF — only when completed */}
                    {scan.status === "completed" && (
                      <button
                        onClick={() => downloadMutation.mutate(scan.scan_id)}
                        disabled={downloadMutation.isPending}
                        className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl font-semibold text-xs text-white
                          bg-gradient-to-r from-brand-600 to-brand-600
                          shadow-[0_3px_10px_rgba(201,169,106,0.25)]
                          hover:shadow-[0_5px_16px_rgba(201,169,106,0.35)]
                          hover:brightness-110
                          active:scale-[0.97]
                          transition-all duration-200
                          disabled:opacity-40 disabled:pointer-events-none"
                      >
                        {downloadMutation.isPending ? (
                          <Loader2 className="w-3.5 h-3.5 animate-spin" />
                        ) : (
                          <Download className="w-3.5 h-3.5" />
                        )}
                        PDF
                      </button>
                    )}
                  </div>
                </div>
              </motion.div>
            ))}
          </AnimatePresence>
        </motion.div>
      )}
    </div>
  );
}
