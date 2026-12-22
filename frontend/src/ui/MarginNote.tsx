import { type ReactNode } from "react";
import { cn } from "@/utils";

interface MarginNoteProps {
  children: ReactNode;
  className?: string;
}

/** DESIGN.md `margin-note` — annotation in the margin column. */
export default function MarginNote({ children, className }: MarginNoteProps) {
  return (
    <aside
      className={cn(
        "rounded-md border border-hairline bg-raised px-md py-sm text-body-sm text-ink",
        className
      )}
    >
      {children}
    </aside>
  );
}
