import { type ReactNode } from "react";
import { cn } from "@/utils";

interface SidebarProps {
  /** Brand block pinned to the top. */
  brand?: ReactNode;
  /** Navigation (filled by the app shell in Phase 3). */
  children?: ReactNode;
  /** Account block pinned to the bottom. */
  footer?: ReactNode;
  collapsed?: boolean;
  className?: string;
}

/**
 * DESIGN.md `sidebar` — 248px column (72px collapsed) on the canvas
 * tone with a hairline edge. Presentational shell only; nav data is
 * wired in by the app shell (Phase 3).
 */
export default function Sidebar({ brand, children, footer, collapsed = false, className }: SidebarProps) {
  return (
    <aside
      className={cn(
        "sticky top-0 flex h-screen flex-col border-r border-hairline bg-canvas p-md",
        collapsed ? "w-[72px]" : "w-[248px]",
        className
      )}
    >
      <div className={cn("mb-md", collapsed && "flex justify-center")}>{brand}</div>
      <nav className="flex-1 overflow-y-auto">{children}</nav>
      {footer && <div className="mt-md border-t border-hairline pt-md">{footer}</div>}
    </aside>
  );
}
