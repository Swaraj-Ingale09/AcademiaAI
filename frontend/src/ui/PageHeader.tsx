import { type ReactNode } from "react";
import { cn } from "@/utils";

interface PageHeaderProps {
  eyebrow?: string;
  title: string;
  subtitle?: string;
  actions?: ReactNode;
  className?: string;
}

/**
 * Shared page header: mono eyebrow with a hairline rule, serif title,
 * 68-character subtitle, action slot. One hierarchy for every tool page.
 */
export default function PageHeader({ eyebrow, title, subtitle, actions, className }: PageHeaderProps) {
  return (
    <header className={cn("flex flex-wrap items-end justify-between gap-md", className)}>
      <div className="min-w-0">
        {eyebrow && (
          <p className="mb-xs flex items-center gap-xs font-mono text-mono uppercase tracking-[0.2em] text-muted">
            <span className="h-px w-6 bg-hairline" aria-hidden="true" />
            {eyebrow}
          </p>
        )}
        <h1 className="font-display text-display-md text-ink">{title}</h1>
        {subtitle && <p className="mt-xs max-w-measure text-body text-muted">{subtitle}</p>}
      </div>
      {actions && <div className="flex shrink-0 items-center gap-xs">{actions}</div>}
    </header>
  );
}
