import { Link } from "react-router-dom";

const COLUMNS = [
  {
    heading: "tools",
    links: [
      { label: "Plagiarism scan", to: "/plagiarism" },
      { label: "AI detector", to: "/ai-detection" },
      { label: "Paraphraser", to: "/paraphraser" },
      { label: "Humanizer", to: "/humanizer" },
    ],
  },
  {
    heading: "workspace",
    links: [
      { label: "Dashboard", to: "/dashboard" },
      { label: "Citations", to: "/citations" },
      { label: "Research", to: "/research" },
      { label: "Scan history", to: "/scan-history" },
    ],
  },
  {
    heading: "company",
    links: [
      { label: "Sign in", to: "/login" },
      { label: "Create account", to: "/register" },
      { label: "Privacy", to: "#" },
      { label: "Terms", to: "#" },
    ],
  },
];

export default function Footer() {
  return (
    <footer className="ink-chapter border-t border-[var(--c-border)] py-14" role="contentinfo">
      <div className="mx-auto max-w-[1440px] px-6 lg:px-12">
        <div className="grid gap-10 md:grid-cols-[1.4fr_1fr_1fr_1fr]">
          {/* Brand */}
          <div>
            <Link to="/" className="flex items-center gap-2.5">
              <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-[var(--c-accent)]">
                <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="#ffffff" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                  <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2" />
                </svg>
              </span>
              <span className="display text-[15px] font-extrabold tracking-tight text-[var(--c-ink)]">
                Academia<span className="text-[var(--c-accent)]">AI</span>
              </span>
            </Link>
            <p className="mt-4 max-w-[34ch] text-[13px] leading-relaxed text-[var(--c-muted)]">
              Writing intelligence for academic work — verifiable, explainable, accountable.
            </p>
            <div className="mt-5 flex items-center gap-2 font-mono text-[11px] text-[var(--c-muted)]">
              <span className="status-pulse" /> all systems operational
            </div>
          </div>

          {/* Columns */}
          {COLUMNS.map((col) => (
            <nav key={col.heading} aria-label={col.heading}>
              <div className="scene-label mb-4">{col.heading}</div>
              <ul className="space-y-2.5">
                {col.links.map((l) => (
                  <li key={l.label}>
                    {l.to.startsWith("#") ? (
                      <a href={l.to} className="text-[13px] text-[var(--c-muted)] transition-colors hover:text-[var(--c-ink)]">
                        {l.label}
                      </a>
                    ) : (
                      <Link to={l.to} className="text-[13px] text-[var(--c-muted)] transition-colors hover:text-[var(--c-ink)]">
                        {l.label}
                      </Link>
                    )}
                  </li>
                ))}
              </ul>
            </nav>
          ))}
        </div>

        <div className="hairline mt-12 mb-6" />

        <div className="flex flex-col items-center justify-between gap-3 sm:flex-row">
          <p className="font-mono text-[11px] text-[var(--c-muted)]">
            © 2026 AcademiaAI · all rights reserved
          </p>
          <p className="font-mono text-[11px] text-[var(--c-muted)]">
            built for verifiers, not guessers
          </p>
        </div>
      </div>
    </footer>
  );
}
