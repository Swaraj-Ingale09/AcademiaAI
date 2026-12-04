import { useEffect, useRef, useState } from "react";
import { motion, useInView } from "framer-motion";
import Reveal from "@/components/motion/Reveal";
import { EXPO_OUT } from "@/lib/cinematic";

/* ── Live micro-demo renderers (one per tool) ── */

function Typewriter({ lines, delay = 0 }: { lines: string[]; delay?: number }) {
  const ref = useRef<HTMLDivElement>(null);
  const inView = useInView(ref, { once: true, margin: "-60px" });
  const [step, setStep] = useState(0);

  useEffect(() => {
    if (!inView) return;
    let i = 0;
    const id = setInterval(() => {
      i += 1;
      setStep(i);
      if (i >= lines.length) clearInterval(id);
    }, 420);
    return () => clearInterval(id);
  }, [inView, lines.length]);

  return (
    <div ref={ref} className="space-y-1.5 font-mono text-[11px] leading-relaxed">
      {lines.map((l, i) => (
        <div
          key={i}
          className="truncate transition-all duration-500"
          style={{
            opacity: i < step ? 1 : 0,
            transform: i < step ? "translateY(0)" : "translateY(4px)",
            transitionDelay: `${delay}ms`,
          }}
        >
          <span className={l.startsWith("+") ? "text-[var(--c-gold)]" : l.startsWith("-") ? "text-[var(--c-hot)]" : "text-[var(--c-muted)]"}>
            {l.replace(/^[+-]/, "")}
          </span>
        </div>
      ))}
      {step < lines.length && <span className="caret text-[var(--c-accent)]" />}
    </div>
  );
}

function ScoreBars({ data }: { data: { label: string; value: number; color: string }[] }) {
  const ref = useRef<HTMLDivElement>(null);
  const inView = useInView(ref, { once: true, margin: "-60px" });
  return (
    <div ref={ref} className="space-y-2.5">
      {data.map((d, i) => (
        <div key={d.label}>
          <div className="mb-1 flex justify-between font-mono text-[10px] text-[var(--c-muted)]">
            <span>{d.label}</span>
            <span style={{ color: d.color }}>{inView ? d.value : 0}%</span>
          </div>
          <div className="h-1 overflow-hidden rounded-full bg-[var(--c-border)]">
            <div
              className="h-full rounded-full transition-[width] duration-1000"
              style={{
                width: inView ? `${d.value}%` : "0%",
                background: d.color,
                transitionDelay: `${i * 120}ms`,
                transitionTimingFunction: "cubic-bezier(0.22,1,0.36,1)",
              }}
            />
          </div>
        </div>
      ))}
    </div>
  );
}

function Pipeline() {
  const ref = useRef<HTMLDivElement>(null);
  const inView = useInView(ref, { once: true, margin: "-60px" });
  const stages = ["extract", "match", "score", "report"];
  return (
    <div ref={ref} className="flex items-center gap-1.5">
      {stages.map((s, i) => (
        <div key={s} className="flex-1">
          <div
            className="h-1 rounded-full transition-all duration-700"
            style={{
              background: inView ? "var(--c-accent)" : "var(--c-border)",
              transitionDelay: `${i * 200}ms`,
              boxShadow: inView ? "0 0 8px rgba(61,123,255,0.55)" : "none",
            }}
          />
          <div className="mt-1.5 text-center font-mono text-[9px] text-[var(--c-muted)]">{s}</div>
        </div>
      ))}
    </div>
  );
}

function DiffDemo() {
  const ref = useRef<HTMLDivElement>(null);
  const inView = useInView(ref, { once: true, margin: "-60px" });
  return (
    <div ref={ref} className="space-y-1 font-mono text-[11px] leading-relaxed">
      <div className="text-[var(--c-hot)] opacity-70">- Furthermore, it is important…</div>
      <div
        className="transition-opacity duration-700"
        style={{ opacity: inView ? 1 : 0, transitionDelay: "500ms" }}
      >
        <span className="text-[var(--c-gold)]">+ Moreover, the data show…</span>
      </div>
      <div
        className="transition-opacity duration-700"
        style={{ opacity: inView ? 1 : 0, transitionDelay: "900ms" }}
      >
        <span className="text-[var(--c-muted)]">change rate </span>
        <span className="text-[var(--c-accent)]">34%</span>
      </div>
    </div>
  );
}

function FormatCheck() {
  const ref = useRef<HTMLDivElement>(null);
  const inView = useInView(ref, { once: true, margin: "-60px" });
  const items = ["IEEE headers", "Citation order", "Figure numbering"];
  return (
    <div ref={ref} className="space-y-1.5">
      {items.map((it, i) => (
        <div
          key={it}
          className="flex items-center justify-between rounded-lg border border-[var(--c-border)] px-2.5 py-1.5 font-mono text-[10px] transition-all duration-500"
          style={{
            opacity: inView ? 1 : 0.3,
            transform: inView ? "translateX(0)" : "translateX(-6px)",
            transitionDelay: `${i * 250}ms`,
          }}
        >
          <span className="text-[var(--c-muted)]">{it}</span>
          <span className="text-[var(--c-gold)]">✓</span>
        </div>
      ))}
    </div>
  );
}

function CitationDemo() {
  const ref = useRef<HTMLDivElement>(null);
  const inView = useInView(ref, { once: true, margin: "-60px" });
  return (
    <div ref={ref} className="font-mono text-[10px] leading-relaxed">
      <div className="text-[var(--c-muted)]">doi: 10.1038/s41586-024-…</div>
      <div
        className="mt-1 truncate transition-opacity duration-700"
        style={{ opacity: inView ? 1 : 0, transitionDelay: "400ms" }}
      >
        <span className="text-[var(--c-ink)]">Nature · Methods · 2024</span>
      </div>
      <div
        className="mt-1 transition-opacity duration-700"
        style={{ opacity: inView ? 1 : 0, transitionDelay: "800ms" }}
      >
        <span className="rounded bg-[color-mix(in_oklab,var(--c-gold)_18%,transparent)] px-1.5 py-0.5 text-[var(--c-gold)]">
          verified via Crossref
        </span>
      </div>
    </div>
  );
}

/* ── Cards ── */

const TOOLS = [
  {
    title: "Plagiarism Scan",
    desc: "Multi-engine similarity search across the open web and academic corpora, with per-match confidence.",
    demo: <Pipeline />,
    tag: "scan",
  },
  {
    title: "AI Detector",
    desc: "20+ metric ensemble scores every paragraph and explains exactly which signals drove the verdict.",
    demo: (
      <ScoreBars
        data={[
          { label: "perplexity", value: 82, color: "var(--c-hot)" },
          { label: "burstiness", value: 64, color: "var(--c-accent)" },
          { label: "human score", value: 91, color: "var(--c-gold)" },
        ]}
      />
    ),
    tag: "detect",
  },
  {
    title: "Paraphraser",
    desc: "Ten rewriting modes with synonym control, freeze words, and a real before/after diff.",
    demo: <DiffDemo />,
    tag: "rewrite",
  },
  {
    title: "Humanizer",
    desc: "Reshapes AI prose into natural academic voice while preserving meaning and citation anchors.",
    demo: (
      <Typewriter
        lines={["- The implementation leverages…", "+ The approach builds on…", "+ …as shown in Table 2"]}
      />
    ),
    tag: "humanize",
  },
  {
    title: "Format Verifier",
    desc: "Nine standards — IEEE, APA, MLA, Chicago, Harvard, Vancouver, Nature, Elsevier, Springer.",
    demo: <FormatCheck />,
    tag: "format",
  },
  {
    title: "Citation Engine",
    desc: "DOI and metadata lookup with duplicate detection, credibility scoring, and export formats.",
    demo: <CitationDemo />,
    tag: "cite",
  },
];

export default function Features() {
  return (
    <section id="tools" className="parchment relative py-24 md:py-32" aria-label="Toolkit">
      <div className="mx-auto max-w-[1440px] px-6 lg:px-12">
        {/* Header */}
        <div className="mb-14 flex flex-col gap-6 md:flex-row md:items-end md:justify-between">
          <div>
            <div className="mb-4 flex items-center gap-3">
              <span className="folio-num">02</span>
              <span className="scene-label">the toolkit</span>
            </div>
            <Reveal>
              <h2 className="display display-lg max-w-[16ch] text-[var(--c-ink)]">
                One desk. <span className="text-[var(--c-accent)]">Six instruments.</span>
              </h2>
            </Reveal>
          </div>
          <Reveal delay={0.1}>
            <p className="max-w-[40ch] text-[15px] leading-relaxed text-[var(--c-muted)]">
              Each tool runs the same disciplined pipeline: extract, verify, explain —
              no black boxes, no silent failures.
            </p>
          </Reveal>
        </div>

        {/* Rack */}
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {TOOLS.map((tool, i) => (
            <Reveal key={tool.title} delay={(i % 3) * 0.08}>
              <motion.article
                whileHover={{ y: -5 }}
                transition={{ duration: 0.3, ease: EXPO_OUT }}
                className="glare glass-surface group flex h-full flex-col rounded-2xl p-6"
              >
                <div className="mb-4 flex items-center justify-between">
                  <span className="rounded-full border border-[var(--c-border)] px-2.5 py-0.5 font-mono text-[10px] tracking-wider text-[var(--c-muted)]">
                    {tool.tag}
                  </span>
                  <span className="scene-label opacity-0 transition-opacity duration-300 group-hover:opacity-100">
                    open →
                  </span>
                </div>

                <h3 className="display mb-2 text-xl font-bold text-[var(--c-ink)]">{tool.title}</h3>
                <p className="mb-5 flex-1 text-[13px] leading-relaxed text-[var(--c-muted)]">{tool.desc}</p>

                {/* Live micro-demo */}
                <div className="rounded-xl border border-[var(--c-border)] bg-[color-mix(in_oklab,var(--c-bg)_60%,transparent)] p-4">
                  {tool.demo}
                </div>
              </motion.article>
            </Reveal>
          ))}
        </div>
      </div>
    </section>
  );
}
