import { useState, useRef } from "react";
import { motion } from "framer-motion";
import { useFormatCheck } from "@/hooks/useFormatCheck";
import { FileCheck, Loader2, Upload, CheckCircle, XCircle } from "lucide-react";

const standards = [
  { id: "ieee",      label: "IEEE" },
  { id: "apa",       label: "APA" },
  { id: "mla",       label: "MLA" },
  { id: "chicago",   label: "Chicago" },
  { id: "harvard",   label: "Harvard" },
  { id: "vancouver", label: "Vancouver" },
  { id: "nature",    label: "Nature" },
  { id: "elsevier",  label: "Elsevier" },
  { id: "springer",  label: "Springer" },
];

type Issue       = { type: string; message: string; suggestion?: string };
type CheckResult = { standard: string; compliant: boolean; score: number; issues: Issue[] };

export default function FormatVerifier() {
  const [text, setText]       = useState("");
  const [selected, setSelected] = useState<string[]>(["apa"]);
  const [result, setResult]   = useState<CheckResult[] | null>(null);
  const fileRef               = useRef<HTMLInputElement>(null);
  const formatMutation        = useFormatCheck();

  const toggle = (id: string) =>
    setSelected((p) => (p.includes(id) ? p.filter((s) => s !== id) : [...p, id]));

  const handleCheck = () => {
    if (!text.trim() || !selected.length) return;
    setResult(null);
    formatMutation.mutate(
      { text, standards: selected },
      { onSuccess: (data) => setResult(data) }
    );
  };

  const handleFile = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || !selected.length) return;
    setResult(null);
    formatMutation.mutate(
      { file, standards: selected },
      { onSuccess: (data) => setResult(data) }
    );
  };

  const loading = formatMutation.isPending;

  return (
    <div className="space-y-6">

      {/* ── Folio marker ───────────────────────────────────────── */}
      <div className="flex items-center gap-4 lens-in">
        <span className="folio-num">01</span>
        <span className="scene-label">format <b>verifier</b></span>
        <div className="hairline flex-1" />
      </div>

      {/* ── Input Card ─────────────────────────────────────────── */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.4 }}
        className="glass-card glare p-6 lens-in"
        style={{ animationDelay: "0.08s" }}
      >
        {/* Header */}
        <div className="flex items-center gap-4 mb-6">
          <div className="tool-icon-wrap bg-gradient-to-br from-brand-400 to-brand-600 shadow-[0_6px_20px_rgba(201,169,106,0.35)]">
            <FileCheck className="w-5 h-5 text-white" />
          </div>
          <div>
            <h2 className="text-lg font-display font-bold tracking-tight text-surface-900 dark:text-white leading-tight">
              Format Verifier
            </h2>
            <p className="text-xs text-surface-500 dark:text-surface-400 mt-0.5">
              Check against 9 academic formatting standards
            </p>
          </div>
        </div>

        {/* Standards Selector */}
        <div className="mb-5">
          <span className="scene-label mb-2.5 block">Select Standards</span>
          <div className="flex flex-wrap gap-2">
            {standards.map((s) => (
              <button
                key={s.id}
                onClick={() => toggle(s.id)}
                className={selected.includes(s.id) ? "mode-pill-active" : "mode-pill"}
              >
                {s.label}
              </button>
            ))}
          </div>
        </div>

        {/* Textarea */}
        <div className="mb-5">
          <label className="label">Document Text</label>
          <textarea
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="Paste document text here to check formatting compliance…"
            rows={8}
            className="textarea-field min-h-[200px] resize-y"
          />
        </div>

        {/* Actions */}
        <div className="flex flex-wrap gap-3">
          <button
            onClick={handleCheck}
            disabled={loading || !text.trim() || !selected.length}
            className="pill glare disabled:opacity-40 disabled:pointer-events-none"
          >
            {loading ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <FileCheck className="w-4 h-4" />
            )}
            {loading ? "Checking…" : "Check Format"}
          </button>

          <input
            ref={fileRef}
            type="file"
            accept=".txt,.pdf,.doc,.docx"
            className="hidden"
            onChange={handleFile}
          />
          <button
            onClick={() => fileRef.current?.click()}
            disabled={loading}
            className="btn-secondary btn-lg"
          >
            <Upload className="w-4 h-4" />
            Upload File
          </button>
        </div>
      </motion.div>

      {/* ── Results ────────────────────────────────────────────── */}
      {result && (
        <motion.div
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4 }}
          className="space-y-4 lens-in"
          style={{ animationDelay: "0.16s" }}
        >
          {result.map((r, i) => (
            <motion.div
              key={i}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: i * 0.07, duration: 0.3 }}
              className="glass-card glare p-6"
            >
              {/* Result Header */}
              <div className="flex items-center gap-3 mb-4">
                <div
                  className={`w-10 h-10 rounded-xl flex items-center justify-center flex-shrink-0 ${
                    r.compliant
                      ? "bg-emerald-100 dark:bg-emerald-500/15"
                      : "bg-red-100 dark:bg-red-500/15"
                  }`}
                >
                  {r.compliant ? (
                    <CheckCircle className="w-5 h-5 text-emerald-500" />
                  ) : (
                    <XCircle className="w-5 h-5 text-red-500" />
                  )}
                </div>

                <div className="flex-1 min-w-0">
                  <h3 className="font-display font-bold tracking-tight text-surface-900 dark:text-white uppercase text-sm">
                    {r.standard}
                  </h3>
                  <p className={`text-xs font-semibold mt-0.5 ${
                    r.compliant ? "text-emerald-500" : "text-red-500"
                  }`}>
                    {r.compliant ? "Compliant" : "Non-Compliant"}
                  </p>
                </div>

                <span className={r.compliant ? "badge-success" : "badge-danger"}>
                  {r.compliant ? "Compliant" : "Non-Compliant"}
                </span>
              </div>

              {/* Compliance score meter — azure→gold signature fill */}
              <div className="flex items-center gap-3 mb-4">
                <span className="scene-label flex-shrink-0">score</span>
                <div className="flex-1 h-2 rounded-full bg-surface-200 dark:bg-white/10 overflow-hidden">
                  <div
                    className="h-full rounded-full bg-gradient-to-r from-brand-500 to-accent-400 transition-all duration-700 ease-out"
                    style={{ width: `${r.score}%` }}
                  />
                </div>
                <span className="text-xs font-mono font-semibold tabular-nums text-accent-600 dark:text-accent-400 flex-shrink-0">
                  {r.score}%
                </span>
              </div>

              {/* Issues */}
              {r.issues.length > 0 && (
                <div className="space-y-2">
                  <span className="scene-label block mb-2">Issues Found</span>
                  {r.issues.map((issue, j) => (
                    <div key={j} className="result-item gap-3">
                      <span className="badge-warning flex-shrink-0">{issue.type}</span>
                      <span className="text-sm text-surface-700 dark:text-surface-300 leading-relaxed">
                        {issue.message}
                      </span>
                    </div>
                  ))}
                </div>
              )}

              {r.issues.length === 0 && r.compliant && (
                <p className="text-sm text-emerald-600 dark:text-emerald-400 flex items-center gap-2">
                  <CheckCircle className="w-4 h-4" />
                  No issues detected — fully compliant with {r.standard.toUpperCase()} guidelines.
                </p>
              )}
            </motion.div>
          ))}
        </motion.div>
      )}
    </div>
  );
}
