import { useRef, useEffect } from "react";
import { gsap, motionOK } from "@/lib/gsap";
import Reveal from "@/components/motion/Reveal";

const WORDS = [
  "Academic", "work", "deserves", "more", "than", "guesswork.", "Every", "claim", "traceable,",
  "every", "source", "verified,", "every", "sentence", "accountable", "—", "intelligence",
  "that", "shows", "its", "work.",
];

/**
 * Scroll-scrubbed word fill: words brighten one by one while a
 * signal thread draws through the sentence.
 */
export default function Manifesto() {
  const rootRef = useRef<HTMLDivElement>(null);
  const lineRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const root = rootRef.current;
    if (!root || !motionOK()) return;

    const ctx = gsap.context(() => {
      const words = gsap.utils.toArray<HTMLElement>(".manifesto-word");
      gsap.set(words, { opacity: 0.16 });
      gsap.set(lineRef.current, { scaleX: 0 });

      const tl = gsap.timeline({
        scrollTrigger: {
          trigger: root,
          start: "top 75%",
          end: "bottom 45%",
          scrub: 0.6,
        },
      });
      tl.to(words, { opacity: 1, duration: 0.5, stagger: 0.35, ease: "none" });
      tl.to(lineRef.current, { scaleX: 1, duration: 1, ease: "none" }, 0);
    }, root);

    return () => ctx.revert();
  }, []);

  return (
    <section id="manifesto" className="parchment relative py-24 md:py-32 lg:py-40" aria-label="Manifesto">
      <div ref={rootRef} className="mx-auto max-w-[1440px] px-6 lg:px-12">
        {/* Folio header */}
        <div className="mb-10 flex items-center gap-4">
          <span className="folio-num">01</span>
          <span className="scene-label">manifesto</span>
          <div className="hairline flex-1" />
        </div>

        <p className="display display-lg max-w-[24ch] text-[var(--c-ink)]">
          {WORDS.map((w, i) => (
            <span key={i} className="manifesto-word inline-block">
              {w}
              {i < WORDS.length - 1 ? "\u00A0" : ""}
            </span>
          ))}
        </p>

        {/* Drawing signal thread */}
        <div className="mt-10 h-px w-full origin-left overflow-hidden">
          <div ref={lineRef} className="grad-rule h-full w-full" />
        </div>

        <Reveal delay={0.1}>
          <p className="mt-8 max-w-[58ch] text-[15px] leading-relaxed text-[var(--c-muted)]">
            AcademiaAI pairs multi-engine similarity search with explainable detection —
            so students, researchers, and institutions can move fast without
            trading away trust.
          </p>
        </Reveal>
      </div>
    </section>
  );
}
