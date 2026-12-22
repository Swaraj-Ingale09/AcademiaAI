import { Link } from "react-router-dom";
import Reveal from "@/components/motion/Reveal";
import SplitReveal from "@/components/motion/SplitReveal";

/**
 * The single post-film chapter: every instrument of the workspace listed as
 * one precise index. Real routes only — no metrics, no micro-demos, nothing
 * presented as live output.
 */
const INSTRUMENTS = [
  { n: "01", name: "Plagiarism scan", desc: "Similarity search with per-match evidence and exportable reports.", to: "/plagiarism" },
  { n: "02", name: "AI detection", desc: "Authenticity signals scored and explained paragraph by paragraph.", to: "/ai-detection" },
  { n: "03", name: "Humanizer", desc: "Rewrites machine-flavoured prose into natural academic voice.", to: "/humanizer" },
  { n: "04", name: "Paraphraser", desc: "Ten rewriting modes with synonym control and live diff.", to: "/paraphraser" },
  { n: "05", name: "Grammar check", desc: "Contextual corrections you accept or reject one by one.", to: "/grammar" },
  { n: "06", name: "Format verifier", desc: "Structure and citation-style validation across nine standards.", to: "/format-check" },
  { n: "07", name: "Citations", desc: "DOI and metadata lookup with verified source threads.", to: "/citations" },
  { n: "08", name: "Research search", desc: "Unified scholarly search across open metadata providers.", to: "/research" },
  { n: "09", name: "Writing analysis", desc: "Readability, vocabulary and coherence metrics in the margin.", to: "/writing" },
  { n: "10", name: "Scan history", desc: "Every run of the workspace, re-openable and exportable.", to: "/scan-history" },
];

export default function Instruments() {
  return (
    <section
      id="tools"
      className="chapter relative scroll-mt-24 border-t border-[var(--c-border)] py-24 md:py-28"
      aria-label="The instruments"
    >
      <div className="mx-auto max-w-[1200px] px-6 lg:px-12">
        <div className="mb-12 flex flex-col gap-6 md:flex-row md:items-end md:justify-between">
          <div>
            <div className="mb-4 flex items-center gap-3">
              <span className="folio-num">01</span>
              <span className="scene-label">the instruments</span>
            </div>
            <h2 className="display display-lg max-w-[16ch] text-[var(--c-ink)]">
              <SplitReveal text="Ten instruments. One record." accentWords={["One", "record"]} />
            </h2>
          </div>
          <Reveal delay={0.1}>
            <p className="max-w-[38ch] text-[14px] leading-relaxed text-[var(--c-muted)]">
              The same sheet you watched travel from draft to proof is the
              sheet these tools work on. Sign in to open any of them.
            </p>
          </Reveal>
        </div>

        {/* raw bench ruler ticks — the proofing-table signature */}
        <div className="rule-ticks mt-8" aria-hidden="true" />

        <ul className="divide-y divide-[var(--c-border)] border-y border-[var(--c-border)]">
          {INSTRUMENTS.map((item, i) => (
            <li key={item.n}>
              <Reveal delay={Math.min(i * 0.03, 0.2)}>
                <Link
                  to={item.to}
                  className="group grid grid-cols-[3rem_1fr] items-baseline gap-4 py-4 transition-colors duration-200 hover:bg-[color-mix(in_oklab,var(--c-surface)_55%,transparent)] md:grid-cols-[4rem_minmax(14rem,20rem)_1fr]"
                >
                  <span className="font-mono text-[11px] tracking-[0.14em] text-[var(--c-muted)]">{item.n}</span>
                  <span className="display text-lg text-[var(--c-ink)] transition-transform duration-200 ease-cine group-hover:translate-x-1">
                    {item.name}
                  </span>
                  <span className="col-span-2 text-[13px] leading-relaxed text-[var(--c-muted)] md:col-span-1">
                    {item.desc}
                    <span
                      className="ml-2 text-[var(--c-accent)] opacity-0 transition-opacity duration-200 group-hover:opacity-100"
                      aria-hidden="true"
                    >
                      →
                    </span>
                  </span>
                </Link>
              </Reveal>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}
