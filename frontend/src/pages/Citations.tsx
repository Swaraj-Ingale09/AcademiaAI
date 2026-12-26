import { useState } from "react";
import { motion } from "framer-motion";
import { useCitations } from "@/hooks/useCitations";
import { BookOpen, Loader2, Copy, Check, ExternalLink } from "lucide-react";

export default function Citations() {
  const [searchQuery, setSearchQuery] = useState("");
  const [doiInput,    setDoiInput]    = useState("");
  const [urlInput,    setUrlInput]    = useState("");
  const [style,       setStyle]       = useState("apa");
  const [copiedId,    setCopiedId]    = useState<number | null>(null);
  const [activeTab,   setActiveTab]   = useState<"doi" | "url" | "search" | "list">("list");

  const { citations, isLoading, generateFromDOI, generateFromURL } = useCitations();

  const handleCopy = (text: string, id: number) => {
    navigator.clipboard.writeText(text);
    setCopiedId(id);
    setTimeout(() => setCopiedId(null), 2000);
  };

  const tabs = [
    { id: "list"   as const, label: "My Citations" },
    { id: "doi"    as const, label: "From DOI"     },
    { id: "url"    as const, label: "From URL"     },
    { id: "search" as const, label: "Search"       },
  ];

  const styles = ["apa", "mla", "chicago", "harvard", "ieee", "vancouver"];

  return (
    <div className="space-y-6">

      {/* ── Folio marker ───────────────────────────────────────── */}
      <div className="flex items-center gap-4 lens-in">
        <span className="folio-num">01</span>
        <span className="scene-label">citation <b>manager</b></span>
        <div className="hairline flex-1" />
      </div>

      {/* ── Header Card ────────────────────────────────────────── */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.4 }}
        className="glass-card glare p-6 lens-in"
        style={{ animationDelay: "0.08s" }}
      >
        {/* Header */}
        <div className="flex items-center gap-4 mb-6">
          <div className="tool-icon-wrap bg-gradient-to-br from-accent-400 to-accent-600 shadow-[0_6px_20px_rgba(125,101,68,0.35)]">
            <BookOpen className="w-5 h-5 text-white" />
          </div>
          <div>
            <h2 className="text-lg font-display font-bold tracking-tight text-surface-900 dark:text-white leading-tight">
              Citation Manager
            </h2>
            <p className="text-xs text-surface-500 dark:text-surface-400 mt-0.5">
              Generate and manage academic citations
            </p>
          </div>
        </div>

        {/* Citation Style Pills */}
        <div className="mb-5">
          <span className="scene-label mb-2.5 block">Citation Style</span>
          <div className="flex flex-wrap gap-2">
            {styles.map((s) => (
              <button
                key={s}
                onClick={() => setStyle(s)}
                className={style === s ? "mode-pill-active" : "mode-pill"}
              >
                {s.toUpperCase()}
              </button>
            ))}
          </div>
        </div>

        {/* Tab Bar */}
        <div className="tabs mb-5">
          {tabs.map((t) => (
            <button
              key={t.id}
              onClick={() => setActiveTab(t.id)}
              className={
                activeTab === t.id
                  ? "tab-item-active bg-brand-50 text-brand-700 dark:bg-brand-500/15 dark:text-brand-300"
                  : "tab-item"
              }
            >
              {t.label}
            </button>
          ))}
        </div>

        {/* DOI Input */}
        {activeTab === "doi" && (
          <div className="flex gap-3">
            <input
              value={doiInput}
              onChange={(e) => setDoiInput(e.target.value)}
              placeholder="10.1234/example.doi"
              className="input-field flex-1"
            />
            <button
              onClick={() => {
                if (doiInput.trim())
                  generateFromDOI.mutate(
                    { doi: doiInput, citation_style: style },
                    { onSuccess: () => setDoiInput("") }
                  );
              }}
              disabled={generateFromDOI.isPending || !doiInput.trim()}
              className="pill glare flex-shrink-0 disabled:opacity-40 disabled:pointer-events-none"
            >
              {generateFromDOI.isPending
                ? <Loader2 className="w-4 h-4 animate-spin" />
                : null}
              Generate
            </button>
          </div>
        )}

        {/* URL Input */}
        {activeTab === "url" && (
          <div className="flex gap-3">
            <input
              value={urlInput}
              onChange={(e) => setUrlInput(e.target.value)}
              placeholder="https://example.com/paper"
              className="input-field flex-1"
            />
            <button
              onClick={() => {
                if (urlInput.trim())
                  generateFromURL.mutate(
                    { url: urlInput, citation_style: style },
                    { onSuccess: () => setUrlInput("") }
                  );
              }}
              disabled={generateFromURL.isPending || !urlInput.trim()}
              className="pill glare flex-shrink-0 disabled:opacity-40 disabled:pointer-events-none"
            >
              {generateFromURL.isPending
                ? <Loader2 className="w-4 h-4 animate-spin" />
                : null}
              Generate
            </button>
          </div>
        )}

        {/* Search Input */}
        {activeTab === "search" && (
          <div>
            <input
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search by title, author, or DOI…"
              className="input-field"
            />
          </div>
        )}
      </motion.div>

      {/* ── Citations List ─────────────────────────────────────── */}
      {(activeTab === "list" || citations.length > 0) && (
        <motion.div
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4 }}
          className="space-y-3 lens-in"
          style={{ animationDelay: "0.16s" }}
        >
          {/* Loading spinner */}
          {isLoading && (
            <div className="glass-card p-10 flex items-center justify-center">
              <Loader2 className="w-7 h-7 animate-spin text-brand-500" />
            </div>
          )}

          {/* Citation cards */}
          {!isLoading && citations.map((c) => (
            <motion.div
              key={c.id}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              className="glass-card glare p-5 hover:shadow-[0_10px_30px_rgba(125,101,68,0.16)] transition-shadow duration-300"
            >
              <div className="flex items-start gap-4">
                {/* Content */}
                <div className="flex-1 min-w-0 space-y-2">
                  {/* Title */}
                  <h3 className="font-display font-bold tracking-tight text-surface-900 dark:text-white leading-snug">
                    {c.title}
                  </h3>

                  {/* Authors + Year */}
                  <p className="text-sm text-surface-500 dark:text-surface-400">
                    {Array.isArray(c.authors) ? c.authors.join(", ") : c.authors}
                    {c.year ? ` (${c.year})` : ""}
                  </p>

                  {/* Formatted citation */}
                  <div className="mono-block text-xs leading-relaxed border-l-2 border-l-accent-400">
                    {c.formatted_citation}
                  </div>

                  {/* Links + style badge */}
                  <div className="flex flex-wrap items-center gap-3 pt-1">
                    {c.doi && (
                      <span className="text-xs text-brand-500 dark:text-brand-400 font-mono">
                        DOI: {c.doi}
                      </span>
                    )}
                    {c.url && (
                      <a
                        href={c.url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-xs text-brand-500 dark:text-brand-400 hover:underline flex items-center gap-1"
                      >
                        <ExternalLink className="w-3 h-3" />
                        View Source
                      </a>
                    )}
                    <span className="badge bg-accent-50 text-accent-700 border border-accent-200/60 dark:bg-accent-500/15 dark:text-accent-300 dark:border-accent-500/20">
                      {c.citation_style.toUpperCase()}
                    </span>
                  </div>
                </div>

                {/* Copy button */}
                <button
                  onClick={() => handleCopy(c.formatted_citation, c.id)}
                  className="btn-ghost btn-icon flex-shrink-0"
                  title="Copy citation"
                >
                  {copiedId === c.id
                    ? <Check className="w-4 h-4 text-emerald-500" />
                    : <Copy className="w-4 h-4" />}
                </button>
              </div>
            </motion.div>
          ))}

          {/* Empty state */}
          {!isLoading && citations.length === 0 && (
            <div className="glass-card p-12 flex flex-col items-center text-center relative">
              <div className="w-16 h-16 rounded-2xl blot bg-gradient-to-br from-accent-500/15 to-brand-500/15 flex items-center justify-center mb-4">
                <BookOpen className="w-8 h-8 text-accent-500 dark:text-accent-400" />
              </div>
              <h3 className="text-base font-display font-semibold tracking-tight text-surface-900 dark:text-white mb-1">
                No Citations Yet
              </h3>
              <p className="text-sm text-surface-500 dark:text-surface-400 max-w-xs">
                Generate a citation from a DOI or URL using the tabs above.
              </p>
              <div className="mt-6 w-40 grad-rule h-px opacity-60" />
            </div>
          )}
        </motion.div>
      )}
    </div>
  );
}
