import { type ReactNode } from "react";

/**
 * PHASE 1 PLACEHOLDER — keeps every protected route rendering while the
 * old shell sits in _legacy. Phase 3 replaces this with the real shell
 * (Sidebar + TopNav + page transition) built from ui/ components.
 */
export default function Layout({ children }: { children: ReactNode }) {
  return (
    <div className="min-h-screen bg-canvas text-ink">
      <main id="main-content">{children}</main>
    </div>
  );
}
