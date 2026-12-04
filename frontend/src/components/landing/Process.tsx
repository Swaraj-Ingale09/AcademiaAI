import { useRef, useEffect } from "react";
import { gsap, motionOK } from "@/lib/gsap";
import Reveal from "@/components/motion/Reveal";

const STEPS = [
  { n: "01", title: "Drop your draft", desc: "Paste text or upload PDF, DOCX, or TXT. Extraction validates MIME types before a single byte is processed." },
  { n: "02", title: "Engines run", desc: "Parallel source queries, TF-IDF and n-gram similarity, ML authenticity scoring — all asynchronous, all logged." },
  { n: "03", title: "Read the evidence", desc: "Every match carries its source, position, similarity score, and a confidence figure you can interrogate." },
  { n: "04", title: "Fix and export", desc: "Rewrite flagged passages in place, re-verify formatting, then export the report as PDF." },
];

/** Signal Thread spine: GSAP scrubs the vertical thread while nodes pop in. */
export default function Process() {
  const rootRef = useRef<HTMLDivElement>(null);
  const spineRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const root = rootRef.current;
    if (!root || !motionOK()) return;

    const ctx = gsap.context(() => {
      gsap.set(spineRef.current, { scaleY: 0 });
      gsap.from(".process-node", {
        scale: 0.4,
        autoAlpha: 0,
        stagger: 0.15,
        ease: "back.out(2)",
        scrollTrigger: {
          trigger: root,
          start: "top 70%",
          end: "bottom 60%",
          scrub: 0.5,
        },
      });
      gsap.to(spineRef.current, {
        scaleY: 1,
        ease: "none",
        scrollTrigger: { trigger: root, start: "top 70%", end: "bottom 60%", scrub: 0.5 },
      });
    }, root);

    return () => ctx.revert();
  }, []);

  return (
    <section id="process" className="ink-chapter relative py-24 md:py-32" aria-label="How it works">
      <div ref={rootRef} className="mx-auto max-w-[1440px] px-6 lg:px-12">
        <div className="mb-14">
          <div className="mb-4 flex items-center gap-3">
            <span className="folio-num">03</span>
            <span className="scene-label">the workflow</span>
          </div>
          <Reveal>
            <h2 className="display display-lg max-w-[18ch] text-[var(--c-ink)]">
              From draft to <span className="text-[var(--c-accent)]">defensible record.</span>
            </h2>
          </Reveal>
        </div>

        <div className="relative grid gap-10 md:grid-cols-[1fr_auto] md:gap-16">
          {/* Steps */}
          <div className="space-y-12">
            {STEPS.map((s) => (
              <div key={s.n} className="process-node grid grid-cols-[auto_1fr] gap-5">
                <span className="display text-4xl font-extrabold leading-none text-[var(--c-border)]">
                  {s.n}
                </span>
                <div>
                  <h3 className="display mb-2 text-xl font-bold text-[var(--c-ink)]">{s.title}</h3>
                  <p className="max-w-[52ch] text-[14px] leading-relaxed text-[var(--c-muted)]">{s.desc}</p>
                </div>
              </div>
            ))}
          </div>

          {/* Spine */}
          <div className="relative hidden w-px md:block" aria-hidden="true">
            <div className="absolute inset-0 bg-[var(--c-border)]" />
            <div
              ref={spineRef}
              className="grad-rule-v absolute inset-0 w-px origin-top"
            />
          </div>
        </div>
      </div>
    </section>
  );
}
