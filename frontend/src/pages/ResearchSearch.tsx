import { useState, useEffect } from "react";
import { motion } from "framer-motion";
import toast from "react-hot-toast";
import { useResearchSearch } from "@/hooks/useResearchSearch";
import { formatNumber } from "@/utils";
import { Search, Loader2, ExternalLink, BookOpen, Calendar, Users } from "lucide-react";

export default function ResearchSearch() {
  const [query,     setQuery]     = useState("");
  const [source,    setSource]    = useState("semantic_scholar");
  const [submitted, setSubmitted] = useState(false);

  const { data, isLoading, isFetching, error } = useResearchSearch(
    query,
    source,
    submitted && query.trim().length > 0
  );
  const loading = isLoading || isFetching;

  useEffect(() => {
    if (error && !loading) {
      toast.error("Search failed. Please try again.");
    }
  }, [error, loading]);

  const handleSearch = () => {
    if (!query.trim()) return;
    setSubmitted(true);
  };

  const sources = [
    { id: "semantic_scholar", label: "Semantic Scholar" },
    { id: "openalex",         label: "OpenAlex"         },
    { id: "crossref",         label: "CrossRef"         },
  ];

  return (
    <div className="space-y-6">

      {/* ── Folio marker ───────────────────────────────────────── */}
      <div className="flex items-center gap-4 lens-in">
        <span className="folio-num">01</span>
        <span className="scene-label">research <b>search</b></span>
        <div className="hairline flex-1" />
      </div>

      {/* ── Search Card ────────────────────────────────────────── */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.4 }}
        className="glass-card glare p-6 lens-in"
        style={{ animationDelay: "0.08s" }}
      >
        {/* Header */}
        <div className="flex items-center gap-4 mb-6">
          <div className="tool-icon-wrap bg-gradient-to-br from-brand-400 to-brand-600 shadow-[0_6px_20px_rgba(125,101,68,0.35)]">
            <Search className="w-5 h-5 text-white" />
          </div>
          <div>
            <h2 className="text-lg font-display font-bold tracking-tight text-surface-900 dark:text-white leading-tight">
              Research Search
            </h2>
            <p className="text-xs text-surface-500 dark:text-surface-400 mt-0.5">
              200M+ academic papers across disciplines
            </p>
          </div>
        </div>

        {/* Source Pills */}
        <div className="mb-5">
          <span className="scene-label mb-2.5 block">Data Source</span>
          <div className="flex flex-wrap gap-2">
            {sources.map((s) => (
              <button
                key={s.id}
                onClick={() => setSource(s.id)}
                className={source === s.id ? "mode-pill-active" : "mode-pill"}
              >
                {s.label}
              </button>
            ))}
          </div>
        </div>

        {/* Search Input Row */}
        <div className="flex gap-3">
          <div className="relative flex-1">
            <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-surface-400 pointer-events-none" />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && handleSearch()}
              placeholder="Search by title, author, topic, or keyword…"
              className="input-field pl-10"
            />
          </div>
          <button
            onClick={handleSearch}
            disabled={loading || !query.trim()}
            className="pill glare disabled:opacity-40 disabled:pointer-events-none flex-shrink-0"
          >
            {loading
              ? <Loader2 className="w-4 h-4 animate-spin" />
              : <Search className="w-4 h-4" />}
          </button>
        </div>
      </motion.div>

      {/* ── Results ────────────────────────────────────────────── */}
      {data && data.results.length > 0 && (
        <motion.div
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4 }}
          className="lens-in"
          style={{ animationDelay: "0.16s" }}
        >
          {/* Count header */}
          <div className="flex items-center justify-between mb-4">
            <p className="text-sm text-surface-500 dark:text-surface-400">
              <span className="font-mono font-semibold text-accent-600 dark:text-accent-400">
                {formatNumber(data.total)}
              </span>{" "}
              results found
            </p>
            <div className="hairline flex-1 ml-4" />
          </div>

          {/* Paper cards */}
          <div className="space-y-3">
            {data.results.map((paper, i) => (
              <motion.div
                key={i}
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: i * 0.05, duration: 0.3 }}
                className="glass-card-hover glare p-5 hover:shadow-[0_10px_30px_rgba(125,101,68,0.16)]"
              >
                <div className="flex items-start gap-4">
                  {/* Content */}
                  <div className="flex-1 min-w-0 space-y-2">
                    {/* Title */}
                    <h3 className="font-display font-semibold tracking-tight text-surface-900 dark:text-white line-clamp-2 leading-snug">
                      {paper.title}
                    </h3>

                    {/* Meta row */}
                    <div className="flex flex-wrap items-center gap-3 text-xs text-surface-500 dark:text-surface-400">
                      {/* Authors */}
                      <span className="flex items-center gap-1.5">
                        <Users className="w-3.5 h-3.5 flex-shrink-0" />
                        <span className="truncate max-w-[280px]">
                          {Array.isArray(paper.authors)
                            ? paper.authors.join(", ")
                            : paper.authors}
                        </span>
                      </span>

                      {/* Year */}
                      {paper.year && (
                        <span className="flex items-center gap-1.5">
                          <Calendar className="w-3.5 h-3.5 flex-shrink-0" />
                          {paper.year}
                        </span>
                      )}

                      {/* Citation count badge */}
                      {paper.citation_count !== undefined && (
                        <span className="badge bg-accent-50 text-accent-700 border border-accent-200/60 dark:bg-accent-500/15 dark:text-accent-300 dark:border-accent-500/20">
                          {formatNumber(paper.citation_count)} citations
                        </span>
                      )}

                      {/* Source badge */}
                      <span className="badge bg-surface-100 dark:bg-white/5 text-surface-600 dark:text-surface-300 border border-surface-200 dark:border-white/10">
                        {paper.source}
                      </span>
                    </div>

                    {/* Abstract */}
                    {paper.abstract && (
                      <p className="text-sm text-surface-600 dark:text-surface-400 line-clamp-3 leading-relaxed">
                        {paper.abstract}
                      </p>
                    )}
                  </div>

                  {/* External link button */}
                  {paper.url && (
                    <a
                      href={paper.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="btn-ghost btn-icon flex-shrink-0 text-surface-400 hover:text-brand-500"
                      title="Open paper"
                    >
                      <ExternalLink className="w-4 h-4" />
                    </a>
                  )}
                </div>
              </motion.div>
            ))}
          </div>
        </motion.div>
      )}

      {/* ── Empty State (search returned nothing) ──────────────── */}
      {data && data.results.length === 0 && !loading && (
        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          className="glass-card p-12 flex flex-col items-center text-center"
        >
          <div className="w-16 h-16 rounded-2xl blot bg-surface-100 dark:bg-surface-800/60 flex items-center justify-center mb-4">
            <BookOpen className="w-8 h-8 text-surface-300 dark:text-surface-600" />
          </div>
          <h3 className="text-base font-display font-semibold tracking-tight text-surface-900 dark:text-white mb-1">
            No Results Found
          </h3>
          <p className="text-sm text-surface-500 dark:text-surface-400 max-w-xs">
            Try different keywords or switch to another data source.
          </p>
          <div className="mt-6 w-40 grad-rule h-px opacity-60" />
        </motion.div>
      )}

      {/* ── Initial State (nothing searched yet) ───────────────── */}
      {!submitted && (
        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4, delay: 0.1 }}
          className="glass-card p-12 flex flex-col items-center text-center"
        >
          <div className="w-16 h-16 rounded-2xl blot-slow bg-gradient-to-br from-brand-500/10 to-accent-500/10 border border-accent-200/40 dark:border-accent-500/20 flex items-center justify-center mb-4">
            <BookOpen className="w-8 h-8 text-accent-500 dark:text-accent-400" />
          </div>
          <h3 className="text-base font-display font-semibold tracking-tight text-surface-900 dark:text-white mb-1">
            Search Academic Papers
          </h3>
          <p className="text-sm text-surface-500 dark:text-surface-400 max-w-xs">
            Search across Semantic Scholar, OpenAlex, and CrossRef databases.
          </p>
          <div className="mt-6 flex items-center gap-2">
            <span className="status-pulse" />
            <span className="scene-label">ready to search</span>
          </div>
        </motion.div>
      )}
    </div>
  );
}
