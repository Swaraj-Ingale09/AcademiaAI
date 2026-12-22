import { type ReactNode } from "react";
import { cn } from "@/utils";
import CropMarks from "./CropMarks";

interface PaperSheetProps {
  children: ReactNode;
  /** Optional sheet caption rendered like a document filing label. */
  label?: string;
  /** Print-proof registration crop marks (default on — the raw bench look). */
  cropMarks?: boolean;
  className?: string;
}

/**
 * The paper metaphor surface: editors and reports stay paper-like in both
 * themes per DESIGN.md — warm paper ground, ink text, hairline margins.
 */
export default function PaperSheet({ children, label, cropMarks = true, className }: PaperSheetProps) {
  return (
    <section
      className={cn(
        "relative rounded-paper border border-[#E7E0D2] bg-paper-light text-ink shadow-md",
        "dark:border-[#302C27] dark:bg-[#F4EFE4]",
        className
      )}
    >
      {cropMarks && <CropMarks />}
      {label && (
        <p className="absolute -top-2.5 left-4 rounded-full border border-[#D3CBB8] bg-paper-light px-2 font-mono text-2xs uppercase tracking-[0.16em] text-ink-muted">
          {label}
        </p>
      )}
      {/* hairline document margins */}
      <div aria-hidden="true" className="pointer-events-none absolute inset-y-4 left-6 w-px bg-[#E7E0D2]" />
      <div aria-hidden="true" className="pointer-events-none absolute inset-y-4 right-6 w-px bg-[#E7E0D2]" />
      <div className="p-6 pl-10 pr-10">{children}</div>
    </section>
  );
}
