import { type ReactNode } from "react";
import { cn } from "@/utils";

interface PanelProps {
  children: ReactNode;
  className?: string;
}

/** DESIGN.md `panel` — the quiet ink container around content. */
export default function Panel({ children, className }: PanelProps) {
  return (
    <div className={cn("rounded-lg border border-hairline bg-surface p-lg text-ink", className)}>
      {children}
    </div>
  );
}
