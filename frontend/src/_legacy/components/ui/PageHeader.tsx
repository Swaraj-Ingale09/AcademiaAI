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
 * Shared page header: eyebrow + editorial title + subtitle + action slot.
 * Uses the centralised page-header/page-title component classes so every
 * tool page shares one typographic hierarchy.
 */
export default function PageHeader({ eyebrow, title, subtitle, actions, className }: PageHeaderProps) {
  return (
    <header className={cn("page-header", className)}>
      <div>
        {eyebrow && (
          <p className="mb-2 inline-flex items-center gap-2 font-mono text-2xs uppercase tracking-[0.2em] text-surface-500 dark:text-surface-400">
            <span className="h-px w-6 bg-proof-400" aria-hidden="true" />
            {eyebrow}
          </p>
        )}
        <h1 className="page-title">{title}</h1>
        {subtitle && <p className="page-subtitle max-w-[68ch]">{subtitle}</p>}
      </div>
      {actions && <div className="flex shrink-0 items-center gap-2">{actions}</div>}
    </header>
  );
}
