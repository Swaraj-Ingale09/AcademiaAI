import { Link } from "react-router-dom";

/**
 * Minimal closing footer — one row of real links, the motto, the identity.
 * No status claims, no giant decorative wordmark, no stacked link farm.
 */
export default function Footer() {
  return (
    <footer className="chapter relative border-t border-[var(--c-border)] py-10" role="contentinfo">
      <div className="mx-auto flex max-w-[1200px] flex-col items-start justify-between gap-6 px-6 sm:flex-row sm:items-center lg:px-12">
        <div className="flex items-center gap-3">
          <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-[var(--c-accent)]">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="#0C0B0A" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2" />
            </svg>
          </span>
          <span className="display text-[15px] text-[var(--c-ink)]">
            Academia<span className="text-[var(--c-accent)]">AI</span>
          </span>
        </div>

        <nav aria-label="Footer" className="flex flex-wrap items-center gap-x-6 gap-y-2">
          <Link to="/plagiarism" className="text-[13px] text-[var(--c-muted)] transition-colors hover:text-[var(--c-ink)]">Plagiarism</Link>
          <Link to="/humanizer" className="text-[13px] text-[var(--c-muted)] transition-colors hover:text-[var(--c-ink)]">Humanizer</Link>
          <Link to="/citations" className="text-[13px] text-[var(--c-muted)] transition-colors hover:text-[var(--c-ink)]">Citations</Link>
          <Link to="/scan-history" className="text-[13px] text-[var(--c-muted)] transition-colors hover:text-[var(--c-ink)]">History</Link>
          <Link to="/login" className="text-[13px] text-[var(--c-muted)] transition-colors hover:text-[var(--c-ink)]">Sign in</Link>
          <Link to="/register" className="text-[13px] font-semibold text-[var(--c-ink)] transition-colors hover:text-[var(--c-accent)]">Create account</Link>
        </nav>

        <p className="font-mono text-[11px] uppercase tracking-[0.16em] text-[var(--c-muted)]">
          Write boldly · Prove everything
        </p>
      </div>
    </footer>
  );
}
