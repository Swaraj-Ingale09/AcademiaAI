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
  /** Gate the reveal animation on genuine API success. */
  reveal?: boolean;
  onCopy?: (text: string) => void;
}

/**
 * Two synchronised document sheets for before/after comparison.
 * The after panel is plain content until `reveal` flips true (real success),
 * then a single restrained reveal runs — never a fake success animation.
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
  const [side, setSide] = useState<"both" | "before" | "after">("both");

  const copy = async () => {
    if (!after) return;
    await navigator.clipboard.writeText(after);
    onCopy?.(after);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="space-y-4">
      {/* view control: keeps both sheets usable on narrow screens */}
      <div className="tabs" role="group" aria-label="Comparison view">
        {(["before", "both", "after"] as const).map((v) => (
          <button
            key={v}
            type="button"
            aria-pressed={side === v}
            onClick={() => setSide(v)}
            className={side === v ? "tab-item-active" : "tab-item"}
          >
            {v === "before" ? "Original" : v === "both" ? "Both" : afterLabel}
          </button>
        ))}
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        {side !== "after" && (
          <PaperSheet label="Original draft">
            <p className="whitespace-pre-wrap text-[15px] leading-[1.6] text-ink">{before}</p>
          </PaperSheet>
        )}

        {side !== "before" && after && (
          <motion.div
            initial={reduce ? false : { opacity: 0, y: 10 }}
            animate={reveal ? { opacity: 1, y: 0 } : { opacity: 1 }}
            transition={{ duration: 0.6, ease: [0.2, 0.8, 0.2, 1] }}
          >
            <PaperSheet label={afterLabel}>
              <p className="whitespace-pre-wrap text-[15px] leading-[1.6] text-ink">{after}</p>
              <div className="mt-4 flex items-center justify-between border-t border-[#E7E0D2] pt-3">
                {meta ? <div className="flex flex-wrap items-center gap-3">{meta}</div> : <span />}
                <button type="button" onClick={copy} className="btn-ghost btn-xs" aria-label={`Copy ${afterLabel.toLowerCase()} text`}>
                  {copied ? <Check className="h-3.5 w-3.5" aria-hidden="true" /> : <Copy className="h-3.5 w-3.5" aria-hidden="true" />}
                  {copied ? "Copied" : "Copy"}
                </button>
              </div>
            </PaperSheet>
          </motion.div>
        )}
      </div>
    </div>
  );
}
