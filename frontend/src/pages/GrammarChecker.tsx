import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { useGrammarCheck } from "@/hooks/useGrammar";
import { SpellCheck, Loader2, RotateCcw, Copy, Check, AlertCircle } from "lucide-react";

const modes = [
  { id: "standard", label: "Standard", desc: "Core grammar fixes"         },
  { id: "academic", label: "Academic", desc: "Formal tone + grammar"      },
  { id: "esl",      label: "ESL",      desc: "English as second language" },
  { id: "strict",   label: "Strict",   desc: "Maximum corrections"        },
];

type Issue = {
  type: string;
  original: string;
  suggestion: string;
  explanation: string;
  severity: string;
  position_start: number;
  position_end: number;
};

export default function GrammarChecker() {
  const [text, setText]   = useState("");
  const [result, setResult] = useState<{ corrected_text: string; issues: Issue[] } | null>(null);
  const [mode, setMode]   = useState("standard");
  const [copied, setCopied] = useState(false);
  const grammarMutation   = useGrammarCheck();

  const handleCheck = () => {
    if (!text.trim()) return;
    grammarMutation.mutate(
      { text, mode },
      { onSuccess: (data) => setResult(data) }
    );
  };

  const handleCopy = async () => {
    if (!result) return;
    await navigator.clipboard.writeText(result.corrected_text);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const loading = grammarMutation.isPending;

  const issueTypeColor = (t: string) => {
    if (t === "grammar")  return "bg-red-100 text-red-600 dark:bg-red-900/30 dark:text-red-400";
    if (t === "spelling") return "bg-accent-100 text-accent-700 dark:bg-accent-500/10 dark:text-accent-300";
    if (t === "style")    return "bg-brand-100 text-brand-700 dark:bg-brand-500/10 dark:text-brand-300";
    return "bg-surface-100 text-surface-600 dark:bg-surface-700/60 dark:text-surface-400";
  };

  return (
    <div className="space-y-5 max-w-3xl mx-auto">

      {/* ── Input Card ─────────────────────────────────────────── */}
      <motion.div
        initial={{ opacity: 0, y: 18 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.45, ease: "easeOut" }}
        className="glass-card glare p-6 lens-in"
        style={{ animationDelay: "0.08s" }}
      >
        {/* Folio marker row */}
        <div className="flex items-center gap-3 mb-4">
          <span className="folio-num">01</span>
          <span className="scene-label">writing <b>grammar</b></span>
          <div className="hairline flex-1" />
          <span className="status-pulse" aria-hidden="true" />
        </div>

        {/* Header */}
        <div className="flex items-center gap-4 mb-6">
          <div className="tool-icon-wrap relative bg-gradient-to-br from-accent-400 to-accent-600
            shadow-[0_6px_20px_rgba(125,101,68,0.35)]">
            <SpellCheck className="w-5 h-5 text-white" />
            <span className="absolute top-1.5 right-1.5 w-1.5 h-1.5 rounded-full bg-brand-500 shadow-[0_0_8px_rgba(125,101,68,0.7)]" />
          </div>
          <div>
            <h2 className="text-lg font-bold font-display tracking-tight text-surface-900 dark:text-white leading-tight">
              Grammar Checker
            </h2>
            <p className="text-xs text-surface-500 dark:text-surface-400 mt-0.5">
              Fix grammar, spelling, and style issues
            </p>
          </div>
        </div>

        {/* ── Mode Pills ───────────────────────────────────────── */}
        <div className="mb-5">
          <span className="section-label mb-2 block">Check Mode</span>
          <div className="flex gap-2 flex-wrap">
            {modes.map((m) => (
              <button
                key={m.id}
                onClick={() => setMode(m.id)}
                title={m.desc}
                className={`${mode === m.id ? "mode-pill-active" : "mode-pill"} glare`}
              >
                {m.label}
              </button>
            ))}
          </div>
        </div>

        {/* ── Textarea ─────────────────────────────────────────── */}
        <div className="mb-5">
          <label className="label">Input Text</label>
          <textarea
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="Paste text to check grammar and spelling..."
            rows={7}
            className="textarea-field min-h-[180px] resize-y"
          />
          <div className="flex justify-end mt-1.5">
            <span className="text-[11px] text-surface-400 dark:text-surface-500">
              {text.length} chars
            </span>
          </div>
        </div>

        {/* ── Actions ──────────────────────────────────────────── */}
        <div className="flex items-center gap-3">
          <button
            onClick={handleCheck}
            disabled={loading || !text.trim()}
            className="pill glare disabled:opacity-40 disabled:cursor-not-allowed"
          >
            {loading ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <SpellCheck className="w-4 h-4" />
            )}
            {loading ? "Checking…" : "Check Grammar"}
          </button>

          <button
            onClick={() => { setText(""); setResult(null); }}
            className="btn-ghost btn btn-lg glare"
          >
            <RotateCcw className="w-4 h-4" />
            Clear
          </button>
        </div>
      </motion.div>

      {/* ── Results ────────────────────────────────────────────── */}
      <AnimatePresence>
        {result && (
          <motion.div
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: 16 }}
            transition={{ duration: 0.4, ease: "easeOut" }}
            className="space-y-4"
          >
            {/* Corrected Text */}
            <div className="glass-card glare p-6 lens-in" style={{ animationDelay: "0.18s" }}>
              <div className="flex items-center justify-between mb-4">
                <div className="flex items-center gap-2.5">
                  <div className="w-8 h-8 rounded-xl bg-gradient-to-br from-emerald-500/15 to-emerald-400/15
                    flex items-center justify-center border border-emerald-500/20 dark:border-emerald-400/20">
                    <SpellCheck className="w-4 h-4 text-emerald-600 dark:text-emerald-400" />
                  </div>
                  <h3 className="text-base font-bold font-display tracking-tight text-surface-900 dark:text-white">
                    Corrected Text
                  </h3>
                </div>
                <button
                  onClick={handleCopy}
                  className="btn-secondary btn btn-sm glare"
                >
                  {copied ? (
                    <Check className="w-3.5 h-3.5 text-emerald-500" />
                  ) : (
                    <Copy className="w-3.5 h-3.5" />
                  )}
                  {copied ? "Copied!" : "Copy"}
                </button>
              </div>
              <div className="mono-block whitespace-pre-wrap leading-relaxed text-sm">
                {result.corrected_text}
              </div>
            </div>

            {/* Issues Found */}
            {result.issues.length > 0 && (
              <div className="glass-card p-6 lens-in" style={{ animationDelay: "0.24s" }}>
                <div className="flex items-center gap-2.5 mb-4">
                  <AlertCircle className="w-4 h-4 text-accent-600 dark:text-accent-400" />
                  <h3 className="text-base font-bold font-display tracking-tight text-surface-900 dark:text-white">
                    Issues Found
                  </h3>
                  <span className="badge bg-accent-50 text-accent-700 border border-accent-200/60 dark:bg-accent-500/10 dark:text-accent-300 dark:border-accent-500/20 ml-1">
                    {result.issues.length}
                  </span>
                </div>

                <div className="space-y-3">
                  {result.issues.map((issue, i) => (
                    <motion.div
                      key={i}
                      initial={{ opacity: 0, y: 8 }}
                      animate={{ opacity: 1, y: 0 }}
                      transition={{ delay: i * 0.04, ease: "easeOut" }}
                      className="result-item flex-col gap-2.5"
                    >
                      {/* Badges row */}
                      <div className="flex items-center gap-2 flex-wrap">
                        <span
                          className={`badge text-[11px] font-semibold px-2.5 py-1 rounded-lg ${issueTypeColor(issue.type)}`}
                        >
                          {issue.type}
                        </span>
                        <span className="badge badge-neutral capitalize">
                          {issue.severity}
                        </span>
                        <span className="text-[11px] text-surface-400 dark:text-surface-500 ml-auto">
                          pos {issue.position_start}
                        </span>
                      </div>

                      {/* Found */}
                      <p className="text-sm text-surface-700 dark:text-surface-300">
                        <span className="text-surface-400 dark:text-surface-500 text-xs font-medium uppercase tracking-wide mr-1.5">
                          Found:
                        </span>
                        <span className="font-mono bg-surface-100 dark:bg-surface-800 px-1.5 py-0.5 rounded text-xs">
                          &quot;{issue.original}&quot;
                        </span>
                      </p>

                      {/* Suggestion */}
                      <p className="text-sm text-emerald-700 dark:text-emerald-400">
                        <span className="font-medium text-xs uppercase tracking-wide mr-1.5 opacity-70">
                          Suggestion:
                        </span>
                        {issue.suggestion}
                      </p>

                      {/* Explanation */}
                      <p className="text-xs text-surface-500 dark:text-surface-500 italic leading-relaxed">
                        {issue.explanation}
                      </p>
                    </motion.div>
                  ))}
                </div>
              </div>
            )}

            {/* No Issues */}
            {result.issues.length === 0 && (
              <motion.div
                initial={{ opacity: 0, scale: 0.97 }}
                animate={{ opacity: 1, scale: 1 }}
                className="glass-card p-10 text-center lens-in"
                style={{ animationDelay: "0.3s" }}
              >
                <div className="w-16 h-16 rounded-full bg-gradient-to-br from-emerald-500/15 to-emerald-400/15
                  border border-emerald-500/25 dark:border-emerald-400/20
                  flex items-center justify-center mx-auto mb-4">
                  <Check className="w-8 h-8 text-emerald-500" />
                </div>
                <h3 className="text-base font-bold font-display tracking-tight text-surface-900 dark:text-white mb-1.5">
                  No Issues Found
                </h3>
                <p className="text-sm text-surface-500 dark:text-surface-400">
                  Your text looks great — no grammar or spelling issues detected.
                </p>
              </motion.div>
            )}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
