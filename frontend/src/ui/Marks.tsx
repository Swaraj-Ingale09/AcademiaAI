import { type ReactNode } from "react";
import { cn } from "@/utils";

interface MarkProps {
  children: ReactNode;
  className?: string;
}

/**
 * DESIGN.md `mark-proof` / `mark-flag` — highlighter marks.
 * Proof Lime behind ink text means "checked"; Flag orange means a problem.
 * In the light theme Flag switches to its -light colour via tokens.
 */
export function MarkProof({ children, className }: MarkProps) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-sm bg-proof px-xs py-0.5 text-label font-medium text-proof-on",
        className
      )}
    >
      {children}
    </span>
  );
}

export function MarkFlag({ children, className }: MarkProps) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-sm bg-flag px-xs py-0.5 text-label font-medium text-canvas",
        className
      )}
    >
      {children}
    </span>
  );
}
