import { useMemo, useState } from "react";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { PenLine, RotateCcw, Wand2 } from "lucide-react";
import { HUMANIZE_MODES, useHumanize, type HumanizeMode, type HumanizeResult } from "@/hooks/useHumanizer";
import {
  BeforeAfterWorkspace,
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeader,
  PaperSheet,
} from "@/components/ui";

const MODE_COPY: Record<HumanizeMode, { label: string; hint: string }> = {
  standard:  { label: "Standard",  hint: "Balanced, naturally varied phrasing" },
  aggressive:{ label: "Aggressive", hint: "Deep structural rewrite for human rhythm" },
  academic:  { label: "Academic",  hint: "Human scholarly voice with hedging" },
};

const MIN_CHARS = 10; // mirrors HumanizeRequestSerializer.text min_length

export default function Humanizer() {
  const reduce = useReducedMotion();
  const [text, setText] = useState("");
  const [mode, setMode] = useState<HumanizeMode>("standard");
  const [result, setResult] = useState<HumanizeResult | null>(null);
  const humanize = useHumanize();

  const words = useMemo(() => (text.trim() ? text.trim().split(/\s+/).length : 0), [text]);
  const chars = text.length;
  const invalid = chars > 0 && chars < MIN_CHARS;
  const canSubmit = chars >= MIN_CHARS && !humanize.isPending;

  const submit = () => {
    if (!canSubmit) return;
    setResult(null);
    humanize.mutate(
      { text, mode },
      { onSuccess: setResult } // reveal animation is gated on this real success
    );
  };

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <PageHeader
        eyebrow="Document Studio · Ink & Proof"
        title="Humanizer"
        subtitle="Turn machine-flavoured drafts into natural, human academic prose. Modes and results come from the live humanize API."
        actions={
          <span className="badge badge-neutral font-mono">
            {words} words · {chars} characters
          </span>
        }
      />

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Editor sheet */}
        <div className="space-y-4 lg:col-span-7">
          <PaperSheet label="Original draft">
            <label htmlFor="humanizer-input" className="sr-only">
              Text to humanize
            </label>
            <textarea
              id="humanizer-input"
              value={text}
              onChange={(e) => setText(e.target.value)}
              rows={12}
              placeholder={`Paste at least ${MIN_CHARS} characters of the draft you want to sound more human…`}
              className="w-full resize-none rounded-paper border border-[#E7E0D2] bg-[#FBF7EF] p-4 font-sans text-[15px] leading-[1.6] text-ink outline-none transition-colors focus:border-[#C9A96A]"
            />
            <div className="mt-4 flex items-center justify-between gap-3">
              <p
                aria-live="polite"
                className={`font-mono text-2xs uppercase tracking-[0.14em] ${
                  invalid ? "text-clay-700 dark:text-clay-300" : "text-ink-muted"
                }`}
              >
                {invalid
                  ? `Add ${MIN_CHARS - chars} more characters to enable humanization`
                  : chars >= MIN_CHARS
                    ? "Ready to humanize"
                    : `At least ${MIN_CHARS} characters required`}
              </p>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => { setText(""); setResult(null); }}
                  className="btn-ghost btn-sm"
                  aria-label="Clear the draft"
                >
                  <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                  Clear
                </button>
                <button
                  type="button"
                  onClick={submit}
                  disabled={!canSubmit}
                  className="btn-primary btn-sm"
                  aria-label="Humanize the draft"
                >
                  <Wand2 className="h-3.5 w-3.5" aria-hidden="true" />
                  {humanize.isPending ? "Humanizing…" : "Humanize"}
                </button>
              </div>
            </div>
          </PaperSheet>

          {/* Mode selector — the three modes the backend actually accepts */}
          <div className="glass-card p-4">
            <p className="label-sm">Humanization mode</p>
            <div className="tabs mt-2" role="group" aria-label="Humanization mode">
              {HUMANIZE_MODES.map((m) => (
                <button
                  key={m}
                  type="button"
                  aria-pressed={mode === m}
                  onClick={() => setMode(m)}
                  className={mode === m ? "tab-item-active" : "tab-item"}
                  title={MODE_COPY[m].hint}
                >
                  {MODE_COPY[m].label}
                </button>
              ))}
            </div>
            <p className="mt-2 text-xs text-surface-500 dark:text-surface-400">{MODE_COPY[mode].hint}</p>
          </div>
        </div>

        {/* Results margin */}
        <div className="space-y-4 lg:col-span-5">
          <AnimatePresence mode="wait">
            {humanize.isPending ? (
              <motion.div key="loading" exit={{ opacity: 0 }}>
                <LoadingState
                  title="Humanizing your draft"
                  description="The rewriting engine is reworking sentence rhythm and transitions. Progress reflects a real request in flight — no simulated percentages."
                />
              </motion.div>
            ) : humanize.isError ? (
              <motion.div key="error" exit={{ opacity: 0 }}>
                <ErrorState
                  title="Humanization failed"
                  description={humanize.error instanceof Error ? humanize.error.message : "The request could not be completed. Try again."}
                  action={{ label: "Retry", onClick: submit }}
                />
              </motion.div>
            ) : result ? (
              <motion.div key="result" initial={false}>
                <PaperSheet label="Humanized sheet">
                  <p className="whitespace-pre-wrap text-[15px] leading-[1.6] text-ink">{result.output}</p>
                  <div className="mt-4 flex flex-wrap items-center gap-x-5 gap-y-2 border-t border-[#E7E0D2] pt-3 font-mono text-2xs uppercase tracking-[0.12em] text-ink-muted">
                    <span>{result.original_word_count} → {result.humanized_word_count} words</span>
                    <span>{(result.duration_ms / 1000).toFixed(1)}s</span>
                    <span className="badge badge-neutral">mode: {result.mode}</span>
                  </div>
                </PaperSheet>
              </motion.div>
            ) : (
              <motion.div key="empty" exit={{ opacity: 0 }}>
                <EmptyState
                  title="No humanized draft yet"
                  description="Paste a draft on the left, choose a mode, and run Humanize. Your original and rewritten text will appear side by side here."
                  icon={<PenLine className="h-5 w-5" aria-hidden="true" />}
                />
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </div>

      {/* Full-width before/after comparison once a real result exists */}
      {result && !reduce && (
        <BeforeAfterWorkspace
          before={text}
          after={result.output}
          afterLabel="Humanized"
          reveal={!humanize.isPending}
          meta={
            <span className="font-mono text-2xs uppercase tracking-[0.12em] text-ink-muted">
              {result.original_word_count} → {result.humanized_word_count} words
            </span>
          }
        />
      )}
    </div>
  );
}
