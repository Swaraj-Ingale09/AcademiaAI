import { type ReactNode } from "react";
import { cn } from "@/utils";

interface CitationChipProps {
  children: ReactNode;
  className?: string;
}

/** DESIGN.md `citation-chip` — a source reference in mono, lime on raised ink. */
export default function CitationChip({ children, className }: CitationChipProps) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-sm bg-[var(--chip-bg)] px-2 py-0.5 font-mono text-mono text-[var(--chip-fg)]",
        className
      )}
    >
      {children}
    </span>
  );
}
