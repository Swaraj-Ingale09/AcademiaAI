import { useState } from "react";
import { motion } from "framer-motion";
import api from "@/services/api";
import toast from "react-hot-toast";
import {
  GitCompare,
  Loader2,
  ArrowLeftRight,
  FileText,
} from "lucide-react";
import { formatNumber, formatPercentage } from "@/utils";

type CompareResult = {
  overall_similarity: number;
  word_overlap: number;
  phrase_overlap: number;
  structural_similarity: number;
  common_words: number;
  unique_to_text1: number;
  unique_to_text2: number;
  common_phrases: number;
  text1_words: number;
  text2_words: number;
  verdict: string;
};

export default function DocumentCompare() {
  const [text1, setText1] = useState("");
  const [text2, setText2] = useState("");
  const [result, setResult] = useState<CompareResult | null>(null);
  const [loading, setLoading] = useState(false);

  const handleCompare = async () => {
    if (!text1.trim() || !text2.trim()) return;
    setLoading(true);
    setResult(null);
    try {
      const { data } = await api.post<CompareResult>("/writing/compare/", { text1, text2 });
      setResult(data);
      toast.success("Comparison complete");
    } catch (err: any) {
      toast.error(err.response?.data?.error || "Comparison failed");
    } finally {
      setLoading(false);
    }
  };

  const simColor = (s: number) => {
    if (s > 70) return "text-red-500";
    if (s > 40) return "text-amber-500";
    return "text-emerald-500";
  };

  return (
    <div className="space-y-6">
      {/* ── Folio marker ── */}
      <div className="flex items-center gap-4 lens-in">
        <span className="folio-num">01</span>
        <span className="scene-label">document <b>compare</b></span>
        <div className="hairline flex-1" />
      </div>

      {/* ── Input Card ── */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5 }}
        className="glass-card glare p-6 lens-in"
        style={{ animationDelay: "0.08s" }}
      >
        {/* Header */}
        <div className="flex items-center gap-4 mb-6">
          <div className="tool-icon-wrap bg-gradient-to-br from-brand-400 to-brand-600 shadow-[0_6px_20px_rgba(125,101,68,0.35)]">
            <GitCompare className="w-5 h-5 text-white" />
          </div>
          <div>
            <h2 className="text-xl font-display font-bold tracking-tight text-surface-900 dark:text-white">
              Document Comparison
            </h2>
            <p className="text-sm text-surface-500 dark:text-surface-400">
              Compare two texts for similarity and overlap
            </p>
          </div>
        </div>

        {/* Two-column textarea layout */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          {/* Text 1 */}
          <div className="flex flex-col gap-2">
            <label className="label">Text 1</label>
            <textarea
              value={text1}
              onChange={(e) => setText1(e.target.value)}
              placeholder="Paste first document (min 20 characters)..."
              className="textarea-field min-h-[220px] resize-y"
            />
            <p className="text-xs text-surface-400 dark:text-surface-500 font-mono tabular-nums">
              {text1.split(/\s+/).filter(Boolean).length} words
            </p>
          </div>

          {/* Text 2 */}
          <div className="flex flex-col gap-2">
            <label className="label">Text 2</label>
            <textarea
              value={text2}
              onChange={(e) => setText2(e.target.value)}
              placeholder="Paste second document (min 20 characters)..."
              className="textarea-field min-h-[220px] resize-y"
            />
            <p className="text-xs text-surface-400 dark:text-surface-500 font-mono tabular-nums">
              {text2.split(/\s+/).filter(Boolean).length} words
            </p>
          </div>
        </div>

        {/* Compare button */}
        <div className="mt-5">
          <button
            onClick={handleCompare}
            disabled={loading || text1.length < 20 || text2.length < 20}
            className="pill glare disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {loading ? (
              <Loader2 className="w-5 h-5 animate-spin" />
            ) : (
              <>
                <ArrowLeftRight className="w-5 h-5" />
                Compare Documents
              </>
            )}
          </button>
        </div>
      </motion.div>

      {/* ── Results ── */}
      {result && (
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5 }}
          className="space-y-5 lens-in"
          style={{ animationDelay: "0.16s" }}
        >
          {/* Overall Similarity */}
          <motion.div
            initial={{ opacity: 0, scale: 0.96 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ delay: 0.08 }}
            className="glass-card glare p-8 text-center"
          >
            <p className={`text-7xl font-display font-black tracking-tight leading-none ${simColor(result.overall_similarity)}`}>
              {formatPercentage(result.overall_similarity)}
            </p>
            <p className="mt-3 text-lg font-display font-bold tracking-tight text-surface-900 dark:text-white">
              Overall Similarity
            </p>
            <p className="mt-1.5 text-sm text-surface-500 dark:text-surface-400 max-w-lg mx-auto leading-relaxed">
              {result.verdict}
            </p>
            <div className="mt-5 mx-auto w-44 grad-rule h-px opacity-70" />
          </motion.div>

          {/* Breakdown cards */}
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            {[
              { label: "Word Overlap",          value: result.word_overlap,           sub: "Unique word matching" },
              { label: "Phrase Overlap",         value: result.phrase_overlap,         sub: "3-gram sequences" },
              { label: "Structural Similarity",  value: result.structural_similarity,  sub: "Sentence patterns" },
            ].map((item, i) => (
              <motion.div
                key={item.label}
                initial={{ opacity: 0, y: 12 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.14 + i * 0.06 }}
                className="glass-card glare p-5 flex flex-col gap-3"
              >
                <div>
                  <p className="scene-label mb-1">{item.label}</p>
                  <p className={`text-3xl font-display font-black leading-none ${simColor(item.value)}`}>
                    {formatPercentage(item.value)}
                  </p>
                  <p className="text-[11px] text-surface-400 dark:text-surface-500 mt-1">{item.sub}</p>
                </div>
                {/* Progress bar — azure→gold signature fill */}
                <div className="w-full h-2 rounded-full bg-surface-200 dark:bg-white/10 overflow-hidden">
                  <motion.div
                    initial={{ width: 0 }}
                    animate={{ width: `${item.value}%` }}
                    transition={{ delay: 0.3 + i * 0.06, duration: 0.7, ease: "easeOut" }}
                    className="h-full rounded-full bg-gradient-to-r from-brand-500 to-accent-400"
                  />
                </div>
              </motion.div>
            ))}
          </div>

          {/* Vocabulary Analysis */}
          <motion.div
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.32 }}
            className="glass-card glare p-6"
          >
            <h3 className="text-base font-display font-bold tracking-tight text-surface-900 dark:text-white mb-4 flex items-center gap-2">
              <div className="w-7 h-7 rounded-lg bg-gradient-to-br from-brand-400 to-brand-600 flex items-center justify-center shadow-sm">
                <FileText className="w-4 h-4 text-white" />
              </div>
              Vocabulary Analysis
            </h3>

            <div className="grid sm:grid-cols-2 gap-3">
              {[
                { label: "Common Words",             value: result.common_words },
                { label: "Unique to Text 1",          value: result.unique_to_text1 },
                { label: "Unique to Text 2",          value: result.unique_to_text2 },
                { label: "Common Phrases (3-grams)",  value: result.common_phrases },
                { label: "Text 1 Word Count",         value: result.text1_words },
                { label: "Text 2 Word Count",         value: result.text2_words },
              ].map((s) => (
                <div key={s.label} className="result-item">
                  <span className="text-sm text-surface-500 dark:text-surface-400">{s.label}</span>
                  <span className="text-sm font-bold text-surface-900 dark:text-white tabular-nums font-mono">
                    {formatNumber(s.value)}
                  </span>
                </div>
              ))}
            </div>
          </motion.div>
        </motion.div>
      )}
    </div>
  );
}
