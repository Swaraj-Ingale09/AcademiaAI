import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { useWritingAnalysis, type WritingMetrics } from "@/hooks/useWritingAnalysis";
import {
  PenTool,
  Loader2,
  BookOpen,
  AlertTriangle,
  CheckCircle,
  BarChart3,
  Lightbulb,
  Hash,
} from "lucide-react";
import { ScoreRing } from "@/components/ui";
import { formatNumber, formatDecimal } from "@/utils";

/* ─── animation variants ─────────────────────────────────────── */
const fadeUp = {
  hidden: { opacity: 0, y: 18 },
  visible: (delay = 0) => ({
    opacity: 1,
    y: 0,
    transition: { duration: 0.45, ease: [0.22, 1, 0.36, 1], delay },
  }),
};

const scaleIn = {
  hidden: { opacity: 0, scale: 0.96 },
  visible: (delay = 0) => ({
    opacity: 1,
    scale: 1,
    transition: { duration: 0.4, ease: [0.22, 1, 0.36, 1], delay },
  }),
};

export default function WritingAnalysis() {
  const [text, setText] = useState("");
  const [result, setResult] = useState<WritingMetrics | null>(null);
  const analysisMutation = useWritingAnalysis();

  const handleAnalyze = () => {
    if (!text.trim()) return;
    setResult(null);
    analysisMutation.mutate(text, { onSuccess: (data) => setResult(data) });
  };

  const loading = analysisMutation.isPending;

  const severityColor = (s: string) => {
    if (s === "high")
      return "bg-red-50 text-red-700 border-red-200/60 dark:bg-red-500/10 dark:text-red-300 dark:border-red-500/20";
    if (s === "medium")
      return "bg-amber-50 text-amber-700 border-amber-200/60 dark:bg-amber-500/10 dark:text-amber-300 dark:border-amber-500/20";
    return "bg-brand-50 text-brand-700 border-brand-200/60 dark:bg-brand-500/15 dark:text-brand-300 dark:border-brand-500/20";
  };

  return (
    <div className="space-y-5">

      {/* ── Folio marker ───────────────────────────────────────── */}
      <div className="flex items-center gap-4 lens-in">
        <span className="folio-num">01</span>
        <span className="scene-label">writing <b>analysis</b></span>
        <div className="hairline flex-1" />
      </div>

      {/* ═══ INPUT CARD ═══════════════════════════════════════════ */}
      <motion.div
        variants={fadeUp}
        initial="hidden"
        animate="visible"
        className="glass-card glare p-6 lens-in"
        style={{ animationDelay: "0.08s" }}
      >
        {/* Header */}
        <div className="flex items-start gap-4 mb-6">
          <div className="tool-icon-wrap bg-gradient-to-br from-accent-400 to-accent-600 shadow-[0_6px_20px_rgba(125,101,68,0.35)]">
            <PenTool className="w-5 h-5 text-white" />
          </div>
          <div className="flex-1 min-w-0">
            <h2 className="text-lg font-display font-bold tracking-tight text-surface-900 dark:text-white leading-tight">
              Writing Quality Analysis
            </h2>
            <p className="text-sm text-surface-500 dark:text-surface-400 mt-0.5">
              Readability indices, grade level, style metrics &amp; actionable suggestions
            </p>
          </div>
          <span className="badge bg-brand-50 text-brand-700 border border-brand-200/60 dark:bg-brand-500/15 dark:text-brand-300 dark:border-brand-500/20 hidden sm:inline-flex">
            <BarChart3 className="w-3 h-3" />
            Deep Analysis
          </span>
        </div>

        {/* Textarea */}
        <div className="relative">
          <label className="label" htmlFor="writing-textarea">
            Text to Analyze
          </label>
          <textarea
            id="writing-textarea"
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="Paste your text to analyze writing quality (minimum 50 characters)…"
            rows={8}
            className="textarea-field min-h-[200px] resize-y"
          />
          <div className="flex items-center justify-between mt-2 px-0.5">
            <span className="text-xs text-surface-400 dark:text-surface-500">
              {text.length > 0 && text.length < 50 && (
                <span className="text-amber-500">
                  {50 - text.length} more characters needed
                </span>
              )}
            </span>
            <span
              className={`text-xs font-mono tabular-nums transition-colors ${
                text.length < 50
                  ? "text-surface-400 dark:text-surface-500"
                  : "text-emerald-500"
              }`}
            >
              {text.length.toLocaleString()} chars
            </span>
          </div>
        </div>

        {/* Submit */}
        <button
          onClick={handleAnalyze}
          disabled={loading || text.length < 50}
          className="pill glare mt-4 disabled:opacity-40 disabled:pointer-events-none"
        >
          {loading ? (
            <>
              <Loader2 className="w-4 h-4 animate-spin" />
              Analyzing…
            </>
          ) : (
            <>
              <PenTool className="w-4 h-4" />
              Analyze Writing
            </>
          )}
        </button>
      </motion.div>

      {/* ═══ RESULTS ══════════════════════════════════════════════ */}
      <AnimatePresence>
        {result && (
          <motion.div
            key="writing-results"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="space-y-5"
          >

            {/* ── Top Row: 3 cards ───────────────────────────────── */}
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">

              {/* Readability Score */}
              <motion.div
                variants={scaleIn}
                initial="hidden"
                animate="visible"
                custom={0.05}
                className="glass-card glare p-5 flex flex-col items-center justify-center text-center gap-3 lens-in"
                style={{ animationDelay: "0.16s" }}
              >
                <p className="scene-label w-full text-center">Readability</p>
                <ScoreRing
                  score={result.readability_score}
                  size={80}
                  strokeWidth={6}
                />
                <div>
                  <p className="text-sm font-display font-bold tracking-tight text-surface-900 dark:text-white leading-tight">
                    Readability Score
                  </p>
                  <p className="text-xs font-mono font-semibold text-accent-600 dark:text-accent-400 mt-0.5 tabular-nums">
                    {result.readability_score} / 100
                  </p>
                </div>
              </motion.div>

              {/* Grade Level */}
              <motion.div
                variants={scaleIn}
                initial="hidden"
                animate="visible"
                custom={0.1}
                className="glass-card glare p-5 flex flex-col items-center justify-center text-center gap-2 lens-in"
                style={{ animationDelay: "0.22s" }}
              >
                <p className="scene-label w-full text-center">Grade Level</p>
                <div className="w-12 h-12 rounded-2xl bg-gradient-to-br from-brand-500/15 to-accent-500/15 border border-brand-500/20 dark:border-brand-500/15 flex items-center justify-center">
                  <BookOpen className="w-6 h-6 text-brand-500 dark:text-brand-400" />
                </div>
                <div>
                  <p className="text-2xl font-display font-bold tracking-tight text-surface-900 dark:text-white leading-none">
                    {result.grade_level}
                  </p>
                  <p className="text-xs text-surface-500 mt-1">Reading Level</p>
                </div>
              </motion.div>

              {/* Key Stats */}
              <motion.div
                variants={scaleIn}
                initial="hidden"
                animate="visible"
                custom={0.15}
                className="glass-card glare p-5 lens-in"
                style={{ animationDelay: "0.28s" }}
              >
                <p className="scene-label mb-3">Key Stats</p>
                <div className="space-y-2.5">
                  {[
                    { label: "Words", value: formatNumber(result.word_count) },
                    { label: "Sentences", value: formatNumber(result.sentence_count) },
                    { label: "Paragraphs", value: formatNumber(result.paragraph_count) },
                    { label: "Avg Words / Sentence", value: result.avg_words_per_sentence },
                  ].map((stat) => (
                    <div
                      key={stat.label}
                      className="flex items-center justify-between"
                    >
                      <span className="text-xs text-surface-500 dark:text-surface-400">
                        {stat.label}
                      </span>
                      <span className="text-xs font-semibold text-surface-900 dark:text-white tabular-nums font-mono">
                        {stat.value}
                      </span>
                    </div>
                  ))}
                </div>
              </motion.div>
            </div>

            {/* ── Readability Indices ────────────────────────────── */}
            <motion.div
              variants={fadeUp}
              initial="hidden"
              animate="visible"
              custom={0.2}
              className="glass-card glare p-6"
            >
              <div className="flex items-center gap-2 mb-5">
                <div className="w-7 h-7 rounded-lg bg-brand-500/10 dark:bg-brand-500/15 flex items-center justify-center">
                  <BarChart3 className="w-3.5 h-3.5 text-brand-500 dark:text-brand-400" />
                </div>
                <div>
                  <p className="scene-label mb-0">Scores</p>
                </div>
                <h3 className="text-base font-display font-bold tracking-tight text-surface-900 dark:text-white ml-1">
                  Readability Indices
                </h3>
              </div>

              <div className="grid sm:grid-cols-3 gap-3">
                {[
                  {
                    label: "Flesch-Kincaid",
                    value: result.flesch_kincaid,
                    desc: "US grade level equivalent",
                  },
                  {
                    label: "Coleman-Liau",
                    value: result.coleman_liau,
                    desc: "Character-based formula",
                  },
                  {
                    label: "ARI",
                    value: result.automated_readability,
                    desc: "Automated Readability Index",
                  },
                ].map((item) => (
                  <div
                    key={item.label}
                    className="result-item flex-col items-start gap-1"
                  >
                    <p className="scene-label">{item.label}</p>
                    <p className="text-2xl font-display font-bold tracking-tight text-accent-600 dark:text-accent-400 tabular-nums leading-none">
                      {item.value}
                    </p>
                    <p className="text-[11px] text-surface-400 dark:text-surface-500">
                      {item.desc}
                    </p>
                  </div>
                ))}
              </div>
            </motion.div>

            {/* ── Quality Metrics ────────────────────────────────── */}
            <motion.div
              variants={fadeUp}
              initial="hidden"
              animate="visible"
              custom={0.25}
              className="glass-card glare p-6"
            >
              <div className="flex items-center gap-2 mb-5">
                <div className="w-7 h-7 rounded-lg bg-accent-500/10 dark:bg-accent-500/15 flex items-center justify-center">
                  <Hash className="w-3.5 h-3.5 text-accent-500 dark:text-accent-400" />
                </div>
                <h3 className="text-base font-display font-bold tracking-tight text-surface-900 dark:text-white">
                  Quality Metrics
                </h3>
              </div>

              <div className="grid sm:grid-cols-2 gap-2">
                {[
                  {
                    label: "Passive Voice",
                    value: `${result.passive_voice_pct}%`,
                    warn: result.passive_voice_pct > 20,
                  },
                  {
                    label: "Adverb Density",
                    value: `${result.adverb_density}%`,
                    warn: result.adverb_density > 3,
                  },
                  {
                    label: "Vocabulary Richness",
                    value: formatDecimal(result.vocabulary_richness, 3),
                    warn: false,
                  },
                  {
                    label: "Sentence Variety",
                    value: formatDecimal(result.sentence_variety, 3),
                    warn: result.sentence_variety < 0.3,
                  },
                  {
                    label: "Transition Density",
                    value: `${result.transition_density}%`,
                    warn: false,
                  },
                  {
                    label: "Chars per Word",
                    value: result.avg_chars_per_word.toString(),
                    warn: result.avg_chars_per_word > 6,
                  },
                ].map((m) => (
                  <div key={m.label} className="result-item">
                    <div className="flex items-center gap-2">
                      <span className="text-sm text-surface-600 dark:text-surface-400">
                        {m.label}
                      </span>
                      {m.warn && (
                        <AlertTriangle className="w-3 h-3 text-amber-500 flex-shrink-0" />
                      )}
                    </div>
                    <span
                      className={`text-sm font-mono font-semibold tabular-nums flex-shrink-0 ${
                        m.warn
                          ? "text-amber-500 dark:text-amber-400"
                          : "text-surface-900 dark:text-white"
                      }`}
                    >
                      {m.value}
                    </span>
                  </div>
                ))}
              </div>
            </motion.div>

            {/* ── Issues ─────────────────────────────────────────── */}
            {result.issues.length > 0 && (
              <motion.div
                variants={fadeUp}
                initial="hidden"
                animate="visible"
                custom={0.3}
                className="glass-card glare p-6"
              >
                <div className="flex items-center gap-2 mb-5">
                  <div className="w-7 h-7 rounded-lg bg-amber-500/10 dark:bg-amber-500/15 flex items-center justify-center">
                    <AlertTriangle className="w-3.5 h-3.5 text-amber-500" />
                  </div>
                  <h3 className="text-base font-display font-bold tracking-tight text-surface-900 dark:text-white">
                    Issues Found
                  </h3>
                  <span className="badge badge-warning ml-auto">
                    {result.issues.length} issue{result.issues.length !== 1 ? "s" : ""}
                  </span>
                </div>

                <div className="space-y-2">
                  {result.issues.map((issue, i) => (
                    <motion.div
                      key={i}
                      initial={{ opacity: 0, x: -6 }}
                      animate={{ opacity: 1, x: 0 }}
                      transition={{ delay: 0.3 + i * 0.04, duration: 0.3 }}
                      className="flex items-start gap-3 p-3.5 rounded-xl bg-surface-50 dark:bg-surface-800/40 border border-surface-200/60 dark:border-surface-700/40"
                    >
                      <span
                        className={`badge border flex-shrink-0 mt-0.5 ${severityColor(
                          issue.severity
                        )}`}
                      >
                        {issue.severity}
                      </span>
                      <p className="text-sm text-surface-700 dark:text-surface-300 leading-relaxed">
                        {issue.message}
                      </p>
                    </motion.div>
                  ))}
                </div>
              </motion.div>
            )}

            {/* ── Suggestions ────────────────────────────────────── */}
            {result.suggestions.length > 0 && (
              <motion.div
                variants={fadeUp}
                initial="hidden"
                animate="visible"
                custom={0.35}
                className="glass-card glare p-6"
              >
                <div className="flex items-center gap-2 mb-5">
                  <div className="w-7 h-7 rounded-lg bg-accent-500/10 dark:bg-accent-500/15 flex items-center justify-center">
                    <Lightbulb className="w-3.5 h-3.5 text-accent-500 dark:text-accent-400" />
                  </div>
                  <h3 className="text-base font-display font-bold tracking-tight text-surface-900 dark:text-white">
                    Suggestions
                  </h3>
                  <span className="badge bg-accent-50 text-accent-700 border border-accent-200/60 dark:bg-accent-500/15 dark:text-accent-300 dark:border-accent-500/20 ml-auto">
                    {result.suggestions.length}
                  </span>
                </div>

                <ul className="space-y-2.5">
                  {result.suggestions.map((s, i) => (
                    <motion.li
                      key={i}
                      initial={{ opacity: 0, x: -6 }}
                      animate={{ opacity: 1, x: 0 }}
                      transition={{ delay: 0.35 + i * 0.04, duration: 0.3 }}
                      className="flex items-start gap-3 text-sm text-surface-700 dark:text-surface-300 leading-relaxed"
                    >
                      <CheckCircle className="w-4 h-4 text-accent-500 dark:text-accent-400 flex-shrink-0 mt-0.5" />
                      {s}
                    </motion.li>
                  ))}
                </ul>
              </motion.div>
            )}

          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
