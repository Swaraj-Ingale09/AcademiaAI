import { type ReactNode } from "react";
import { cn } from "@/utils";

interface TopNavProps {
  /** Brand / breadcrumb cluster at the left. */
  left?: ReactNode;
  /** Centre or right-hand content (search, tabs). */
  children?: ReactNode;
  /** Actions cluster at the right (theme toggle, account). */
  actions?: ReactNode;
  className?: string;
}

/**
 * DESIGN.md `top-nav` — 72px bar on the canvas tone with a hairline
 * under-edge. Static, flat, no blur or transparency.
 */
export default function TopNav({ left, children, actions, className }: TopNavProps) {
  return (
    <header
      className={cn(
        "sticky top-0 z-40 flex h-xxl items-center border-b border-hairline bg-canvas",
        className
      )}
    >
      <div className="mx-auto flex w-full max-w-container items-center gap-lg px-lg">
        {left && <div className="flex shrink-0 items-center gap-xs">{left}</div>}
        <div className="flex min-w-0 flex-1 items-center gap-md">{children}</div>
        {actions && <div className="flex shrink-0 items-center gap-xs">{actions}</div>}
      </div>
    </header>
  );
}
