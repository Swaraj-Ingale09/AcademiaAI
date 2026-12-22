import { useEffect } from "react";

const structuredData = {
  "@context": "https://schema.org",
  "@type": "SoftwareApplication",
  name: "AcademiaAI",
  applicationCategory: "EducationalApplication",
  operatingSystem: "Web",
  description:
    "AI-powered academic integrity platform for plagiarism detection, AI content detection, grammar checking, paraphrasing, format verification, and citation management.",
  url: "https://academiaai.com",
};

/**
 * Landing — PHASE 1 PLACEHOLDER.
 *
 * The old film lives in src/_legacy. Phase 5 rebuilds it in src/film/
 * from docs/reference: one persistent canvas, one sheet, GSAP scroll.
 * This placeholder keeps the route, SEO payload and structure working.
 */
export default function Landing() {
  useEffect(() => {
    document.title = "AcademiaAI — Write boldly. Prove everything.";
    return () => {
      window.scrollTo(0, 0);
    };
  }, []);

  return (
    <div className="min-h-screen bg-canvas text-ink">
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: JSON.stringify(structuredData) }}
      />
      <main id="main-content" className="mx-auto flex max-w-container flex-col gap-section px-lg py-section">
        <header>
          <p className="font-mono text-mono uppercase tracking-[0.2em] text-muted">
            Academic integrity workspace
          </p>
          <h1 className="mt-md max-w-[16ch] font-display text-display-xl">
            Write boldly.{" "}
            <span className="rounded-sm bg-[var(--proof-fill)] px-xxs text-[var(--proof-text)]">
              Prove
            </span>{" "}
            everything.
          </h1>
          <p className="mt-lg max-w-measure text-body text-muted">
            From draft to proof — plagiarism checks, AI detection, grammar,
            paraphrasing, citations and format verification in one scholarly
            workspace.
          </p>
        </header>

        <section aria-label="Placeholder — landing film arrives in Phase 5">
          <p className="rounded-md border border-dashed border-hairline p-lg text-body-sm text-muted">
            The landing film (retrieve → scan → understand → work → verify →
            seal) arrives in Phase 5.
          </p>
        </section>
      </main>
    </div>
  );
}
