import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { useParaphrase } from "@/hooks/useParaphraser";
import { PenTool, Loader2, RotateCcw, Copy, Check, ChevronDown, History } from "lucide-react";

const modes = [
  { id: "standard",  label: "Standard",  desc: "Balanced rewrite"        },
  { id: "fluency",   label: "Fluency",   desc: "Smooth & natural"        },
  { id: "formal",    label: "Formal",    desc: "Academic tone"           },
  { id: "academic",  label: "Academic",  desc: "Research writing"        },
  { id: "simplify",  label: "Simplify",  desc: "Easy to read"            },
  { id: "creative",  label: "Creative",  desc: "Expressive rewrite"      },
  { id: "expand",    label: "Expand",    desc: "Add more detail"         },
  { id: "shorten",   label: "Shorten",   desc: "Be concise"              },
  { id: "humanize",  label: "Humanize",  desc: "Sound human"             },
];

export default function Paraphraser() {
  const [text, setText]               = useState("");
  const [result, setResult]           = useState("");
  const [mode, setMode]               = useState("standard");
  const [synonymLevel, setSynonymLevel] = useState(3);
  const [copied, setCopied]           = useState(false);
  const [history, setHistory]         = useState<{ input: string; output: string; mode: string }[]>([]);
  const [showModes, setShowModes]     = useState(false);
  const paraphraseMutation            = useParaphrase();

  const handleParaphrase = () => {
    if (!text.trim()) return;
    paraphraseMutation.mutate(
      { text, mode, synonym_level: synonymLevel / 5 },
      {
        onSuccess: (data) => {
          setResult(data.output);
          setHistory((p) => [{ input: text, output: data.output, mode }, ...p.slice(0, 9)]);
        },
      }
    );
  };

  const handleCopy = async () => {
    await navigator.clipboard.writeText(result);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const loading     = paraphraseMutation.isPending;
  const currentMode = modes.find((m) => m.id === mode);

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
          <span className="scene-label">writing <b>paraphrase</b></span>
          <div className="hairline flex-1" />
          <span className="status-pulse" aria-hidden="true" />
        </div>

        {/* Header */}
        <div className="flex items-center gap-4 mb-6">
          <div className="tool-icon-wrap relative bg-gradient-to-br from-accent-400 to-accent-600 shadow-[0_6px_20px_rgba(203,163,91,0.35)]">
            <PenTool className="w-5 h-5 text-white" />
            <span className="absolute top-1.5 right-1.5 w-1.5 h-1.5 rounded-full bg-brand-500 shadow-[0_0_8px_rgba(201,169,106,0.7)]" />
          </div>
          <div>
            <h2 className="text-lg font-bold font-display tracking-tight text-surface-900 dark:text-white leading-tight">
              Paraphraser
            </h2>
            <p className="text-xs text-surface-500 dark:text-surface-400 mt-0.5">
              9 AI-powered rewriting modes
            </p>
          </div>
        </div>

        {/* ── Mode Selector Dropdown ─────────────────────────── */}
        <div className="mb-5">
          <span className="section-label mb-2 block">Rewrite Mode</span>
          <div className="relative">
            <button
              onClick={() => setShowModes((s) => !s)}
              className="inline-flex items-center gap-2.5 px-4 py-2.5 rounded-xl
                bg-surface-50 dark:bg-surface-800/60
                border border-surface-200 dark:border-surface-700/60
                text-sm font-medium text-surface-700 dark:text-surface-200
                hover:border-brand-500/50 dark:hover:border-brand-500/50
                transition-all duration-150 min-w-[180px] justify-between
                glare"
            >
              <span className="flex items-center gap-2">
                <span className="w-2 h-2 rounded-full bg-brand-500" />
                {currentMode?.label}
              </span>
              <ChevronDown
                className={`w-4 h-4 text-surface-400 transition-transform duration-200 ${
                  showModes ? "rotate-180" : ""
                }`}
              />
            </button>

            <AnimatePresence>
              {showModes && (
                <motion.div
                  initial={{ opacity: 0, y: -6, scale: 0.97 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  exit={{ opacity: 0, y: -6, scale: 0.97 }}
                  transition={{ duration: 0.15, ease: "easeOut" }}
                  className="absolute z-30 mt-2 w-64 glass-panel rounded-2xl p-1.5 shadow-xl"
                >
                  {modes.map((m) => (
                    <button
                      key={m.id}
                      onClick={() => { setMode(m.id); setShowModes(false); }}
                      className={`w-full text-left px-3.5 py-2.5 rounded-xl text-sm transition-all duration-100 ${
                        mode === m.id
                          ? "bg-brand-50 dark:bg-brand-500/15 text-brand-700 dark:text-brand-300"
                          : "text-surface-700 dark:text-surface-300 hover:bg-surface-100 dark:hover:bg-surface-800/60"
                      }`}
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-medium">{m.label}</span>
                        {mode === m.id && (
                          <span className="w-1.5 h-1.5 rounded-full bg-brand-500" />
                        )}
                      </div>
                      <div className="text-xs text-surface-500 dark:text-surface-500 mt-0.5">
                        {m.desc}
                      </div>
                    </button>
                  ))}
                </motion.div>
              )}
            </AnimatePresence>
          </div>
        </div>

        {/* ── Synonym Level Slider ──────────────────────────── */}
        <div className="mb-5">
          <div className="flex items-center justify-between mb-2">
            <span className="label">Synonym Level</span>
            <span className="badge badge-brand">{synonymLevel} / 5</span>
          </div>
          <input
            type="range"
            min={1}
            max={5}
            value={synonymLevel}
            onChange={(e) => setSynonymLevel(Number(e.target.value))}
            className="w-full accent-brand-500 cursor-pointer"
          />
          <div className="flex justify-between mt-1.5">
            <span className="text-[11px] text-surface-400 dark:text-surface-500">Minimal</span>
            <span className="text-[11px] text-surface-400 dark:text-surface-500">Maximum</span>
          </div>
        </div>

        {/* ── Textarea ─────────────────────────────────────── */}
        <div className="mb-5">
          <label className="label">Input Text</label>
          <textarea
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="Enter text to paraphrase (min 50 characters)..."
            rows={7}
            className="textarea-field min-h-[160px] resize-y"
          />
          <div className="flex justify-end mt-1.5">
            <span className="text-[11px] text-surface-400 dark:text-surface-500">
              {text.length} chars
            </span>
          </div>
        </div>

        {/* ── Actions ──────────────────────────────────────── */}
        <div className="flex items-center gap-3">
          <button
            onClick={handleParaphrase}
            disabled={loading || text.length < 50}
            className="pill glare disabled:opacity-40 disabled:cursor-not-allowed"
          >
            {loading ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <PenTool className="w-4 h-4" />
            )}
            {loading ? "Paraphrasing…" : "Paraphrase"}
          </button>

          <button
            onClick={() => { setText(""); setResult(""); }}
            className="btn-ghost btn btn-lg glare"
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
            className="glass-card p-6"
          >
            <div className="flex items-center justify-between mb-4 lens-in" style={{ animationDelay: "0.18s" }}>
              <div className="flex items-center gap-2.5">
                <div className="w-8 h-8 rounded-xl bg-gradient-to-br from-accent-500/20 to-accent-400/20
                  flex items-center justify-center border border-accent-500/20 dark:border-accent-400/20">
                  <PenTool className="w-4 h-4 text-accent-600 dark:text-accent-400" />
                </div>
                <h3 className="text-base font-bold font-display tracking-tight text-surface-900 dark:text-white">
                  Paraphrased Result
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
            <div
              className="mono-block whitespace-pre-wrap leading-relaxed text-sm lens-in"
              style={{ animationDelay: "0.24s" }}
            >
              {result}
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* ── History Card ───────────────────────────────────────── */}
      <AnimatePresence>
        {history.length > 1 && (
          <motion.div
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: 16 }}
            transition={{ duration: 0.4, ease: "easeOut", delay: 0.05 }}
            className="glass-card p-6"
          >
            <div className="flex items-center gap-2.5 mb-4 lens-in" style={{ animationDelay: "0.3s" }}>
              <History className="w-4 h-4 text-accent-600 dark:text-accent-400" />
              <h3 className="text-base font-bold font-display tracking-tight text-surface-900 dark:text-white">
                Recent Rewrites
              </h3>
              <span className="badge badge-neutral ml-auto">
                {Math.min(history.length - 1, 4)}
              </span>
            </div>
            <div className="space-y-2.5 lens-in" style={{ animationDelay: "0.34s" }}>
              {history.slice(1, 5).map((h, i) => (
                <motion.div
                  key={i}
                  initial={{ opacity: 0, x: -8 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ delay: i * 0.04 }}
                  className="result-item gap-3"
                >
                  <div className="flex-1 min-w-0">
                    <p className="text-xs text-surface-500 dark:text-surface-400 line-clamp-2 leading-relaxed">
                      {h.output}
                    </p>
                  </div>
                  <span className="badge badge-brand flex-shrink-0 capitalize">
                    {h.mode}
                  </span>
                </motion.div>
              ))}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
