import { useState, type ReactNode } from "react";
import { motion, useReducedMotion } from "framer-motion";
import { Check, Copy } from "lucide-react";
import PaperSheet from "./PaperSheet";

interface BeforeAfterWorkspaceProps {
  before: string;
  after?: string;
  afterLabel?: string;
  /** Metadata row rendered under the result sheet (must be real API data). */
  meta?: ReactNode;
  /** Gate the reveal on genuine API success — never a fake success animation. */
  reveal?: boolean;
  onCopy?: (text: string) => void;
}

/**
 * Two document sheets side by side: the original on paper, the result
 * revealed only when `reveal` flips true (real API success).
 */
export default function BeforeAfterWorkspace({
  before,
  after,
  afterLabel = "Result",
  meta,
  reveal = false,
  onCopy,
}: BeforeAfterWorkspaceProps) {
  const reduce = useReducedMotion();
  const [copied, setCopied] = useState(false);

  const handleCopy = () => {
    if (!after) return;
    onCopy?.(after);
    navigator.clipboard?.writeText(after).then(
      () => {
        setCopied(true);
        setTimeout(() => setCopied(false), 1600);
      },
      () => undefined
    );
  };

  return (
    <div className="space-y-md">
      <div className="grid gap-lg lg:grid-cols-2">
        <PaperSheet label="Original">{before}</PaperSheet>

        <div className="relative">
          <p className="mb-xs pl-xs font-mono text-mono uppercase tracking-[0.16em] text-muted">
            {afterLabel}
          </p>
          <section className="rounded-sm bg-paper p-6 font-display text-sheet text-paper-ink shadow-sheet sm:p-12">
            {after ? (
              <motion.div
                initial={reduce || !reveal ? false : { opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.7, ease: [0.16, 1, 0.3, 1] }}
              >
                {after}
              </motion.div>
            ) : (
              <p className="text-paper-ink opacity-70">Awaiting result…</p>
            )}
          </section>

          {after && (
            <button
              type="button"
              onClick={handleCopy}
              className="mt-xs inline-flex items-center gap-1 rounded-pill border border-hairline px-sm py-1 text-label text-ink transition-colors duration-quick ease-ease hover:bg-surface"
            >
              {copied ? <Check className="h-3.5 w-3.5 text-[var(--proof-text)]" /> : <Copy className="h-3.5 w-3.5" />}
              {copied ? "Copied" : "Copy"}
            </button>
          )}
        </div>
      </div>

      {meta && <div className="text-body-sm text-muted">{meta}</div>}
    </div>
  );
}
