import { type ReactNode } from "react";
import { cn } from "@/utils";

interface PaperSheetProps {
  children: ReactNode;
  /** Document filing label rendered above the sheet edge. */
  label?: string;
  /** Slight tilt — used where a sheet stands beside a form (auth pages). */
  tilt?: boolean;
  className?: string;
}

/**
 * DESIGN.md `paper-sheet` — the hero surface. Warm paper with ink text,
 * 4px radius, 48px padding, serif body. Identical in both themes; only
 * the shadow separates it from the canvas.
 */
export default function PaperSheet({ children, label, tilt = false, className }: PaperSheetProps) {
  return (
    <div className="relative">
      {label && (
        <p className="mb-xs pl-xs font-mono text-mono uppercase tracking-[0.16em] text-muted">
          {label}
        </p>
      )}
      <section
        className={cn(
          "rounded-sm bg-paper p-6 font-display text-sheet text-paper-ink shadow-sheet sm:p-12",
          "transition-transform duration-scene",
          tilt && "-rotate-[1.5deg] hover:rotate-0",
          className
        )}
      >
        {children}
      </section>
    </div>
  );
}
