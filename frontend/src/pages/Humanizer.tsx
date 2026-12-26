import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { useHumanize } from "@/hooks/useHumanizer";
import { Sparkles, Loader2, RotateCcw, Copy, Check, ArrowRight } from "lucide-react";

const modes = [
  { id: "standard",   label: "Standard",   desc: "Balanced humanization"         },
  { id: "aggressive", label: "Aggressive", desc: "Deep rewrite for high detection"},
  { id: "academic",   label: "Academic",   desc: "Formal academic tone"           },
];

/** Count words in a string, returns 0 for empty/whitespace */
const wordCount = (str: string) =>
  str.trim() ? str.trim().split(/\s+/).length : 0;

export default function Humanizer() {
  const [text, setText]     = useState("");
  const [result, setResult] = useState("");
  const [mode, setMode]     = useState("standard");
  const [copied, setCopied] = useState(false);
  const humanizeMutation    = useHumanize();

  const handleHumanize = () => {
    if (!text.trim()) return;
    humanizeMutation.mutate(
      { text, mode },
      { onSuccess: (data) => setResult(data.output) }
    );
  };

  const handleCopy = async () => {
    await navigator.clipboard.writeText(result);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const loading = humanizeMutation.isPending;

  const beforeWords = wordCount(text);
  const afterWords  = wordCount(result);

  return (
    <div className="space-y-5 max-w-3xl mx-auto">

      {/* ── Folio marker ───────────────────────────────────────── */}
      <div className="flex items-center gap-4 lens-in">
        <span className="folio-num">01</span>
        <span className="scene-label">the <b>humanizer</b></span>
        <div className="hairline flex-1" />
      </div>

      {/* ── Input Card ─────────────────────────────────────────── */}
      <motion.div
        initial={{ opacity: 0, y: 18 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.45, ease: "easeOut" }}
        className="glass-card glare p-6 lens-in"
        style={{ animationDelay: "0.08s" }}
      >
        {/* Header */}
        <div className="flex items-center gap-4 mb-6">
          <div className="tool-icon-wrap bg-gradient-to-br from-accent-400 to-accent-600
            shadow-[0_4px_14px_rgba(125,101,68,0.35)]">
            <Sparkles className="w-5 h-5 text-white" />
          </div>
          <div>
            <h2 className="text-lg font-display font-bold tracking-tight text-surface-900 dark:text-white leading-tight">
              AI Humanizer
            </h2>
            <p className="text-xs text-surface-500 dark:text-surface-400 mt-0.5">
              Transform AI text to sound naturally human
            </p>
          </div>
        </div>

        {/* ── Mode Pills ───────────────────────────────────────── */}
        <div className="mb-5">
          <span className="scene-label mb-2 block">Humanization Mode</span>
          <div className="flex gap-2 flex-wrap">
            {modes.map((m) => (
              <button
                key={m.id}
                onClick={() => setMode(m.id)}
                title={m.desc}
                className={mode === m.id ? "mode-pill-active" : "mode-pill"}
              >
                {m.label}
              </button>
            ))}
          </div>
        </div>

        {/* ── Textarea ─────────────────────────────────────────── */}
        <div className="mb-5">
          <label className="label">AI-Generated Text</label>
          <textarea
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="Paste AI-generated text to humanize (min 100 characters)..."
            rows={7}
            className="textarea-field min-h-[180px] resize-y"
          />
          <div className="flex justify-between mt-1.5">
            <span className="text-[11px] text-surface-400 dark:text-surface-500">
              {beforeWords} words
            </span>
            <span className="text-[11px] text-surface-400 dark:text-surface-500">
              {text.length} chars
            </span>
          </div>
        </div>

        {/* ── Actions ──────────────────────────────────────────── */}
        <div className="flex items-center gap-3">
          <button
            onClick={handleHumanize}
            disabled={loading || text.length < 100}
            className="pill glare disabled:opacity-40 disabled:cursor-not-allowed"
          >
            {loading ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <Sparkles className="w-4 h-4" />
            )}
            {loading ? "Humanizing…" : "Humanize"}
          </button>

          <button
            onClick={() => { setText(""); setResult(""); }}
            className="btn-ghost btn btn-lg"
          >
            <RotateCcw className="w-4 h-4" />
            Clear
          </button>
        </div>
      </motion.div>

      {/* ── Result Card ────────────────────────────────────────── */}
      <AnimatePresence>
        {result && (
          <motion.div
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: 16 }}
            transition={{ duration: 0.4, ease: "easeOut" }}
            className="glass-card glare p-6"
          >
            {/* Card header */}
            <div className="flex items-center justify-between mb-4 lens-in" style={{ animationDelay: "0.16s" }}>
              <div className="flex items-center gap-2.5">
                <div className="w-8 h-8 rounded-xl bg-gradient-to-br from-accent-500/15 to-accent-400/15
                  flex items-center justify-center border border-accent-500/20 dark:border-accent-400/20">
                  <Sparkles className="w-4 h-4 text-accent-600 dark:text-accent-400" />
                </div>
                <h3 className="text-base font-display font-bold tracking-tight text-surface-900 dark:text-white">
                  Humanized Result
                </h3>
              </div>
              <button
                onClick={handleCopy}
                className="btn-secondary btn btn-sm"
              >
                {copied ? (
                  <Check className="w-3.5 h-3.5 text-emerald-500" />
                ) : (
                  <Copy className="w-3.5 h-3.5" />
                )}
                {copied ? "Copied!" : "Copy"}
              </button>
            </div>

            {/* Output text — clean readable block (not mono) */}
            <div className="p-4 rounded-xl
              bg-surface-50 dark:bg-surface-900/50
              border border-surface-200/60 dark:border-surface-700/40
              border-l-2 border-l-brand-500">
              <p className="text-sm text-surface-700 dark:text-surface-200
                leading-[1.85] whitespace-pre-wrap">
                {result}
              </p>
            </div>

            {/* Before / After word count */}
            {beforeWords > 0 && afterWords > 0 && (
              <div className="mt-4 flex items-center gap-3 p-3 rounded-xl
                bg-surface-50 dark:bg-surface-800/40
                border border-surface-200/60 dark:border-surface-700/40">
                <div className="text-center flex-1">
                  <div className="text-[11px] text-surface-400 dark:text-surface-500 uppercase tracking-wide mb-0.5">
                    Before
                  </div>
                  <div className="text-base font-bold text-surface-700 dark:text-surface-300">
                    {beforeWords}
                    <span className="text-xs font-normal text-surface-400 dark:text-surface-500 ml-1">
                      words
                    </span>
                  </div>
                </div>

                <ArrowRight className="w-4 h-4 text-accent-500 flex-shrink-0" />

                <div className="text-center flex-1">
                  <div className="text-[11px] text-surface-400 dark:text-surface-500 uppercase tracking-wide mb-0.5">
                    After
                  </div>
                  <div className="text-base font-bold text-accent-600 dark:text-accent-400">
                    {afterWords}
                    <span className="text-xs font-normal text-surface-400 dark:text-surface-500 ml-1">
                      words
                    </span>
                  </div>
                </div>

                {afterWords !== beforeWords && (
                  <div className="text-center flex-1 border-l border-surface-200 dark:border-surface-700/50 pl-3">
                    <div className="text-[11px] text-surface-400 dark:text-surface-500 uppercase tracking-wide mb-0.5">
                      Δ Words
                    </div>
                    <div className="text-base font-bold text-brand-600 dark:text-brand-400">
                      {afterWords > beforeWords ? "+" : ""}
                      {afterWords - beforeWords}
                    </div>
                  </div>
                )}
              </div>
            )}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
