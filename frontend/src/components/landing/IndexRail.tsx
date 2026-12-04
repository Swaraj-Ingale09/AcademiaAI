import { useRef, useEffect } from "react";
import { gsap, motionOK } from "@/lib/gsap";

const ROW_A = [
  "Plagiarism Scan",
  "AI Detector",
  "Paraphraser",
  "Humanizer",
  "Grammar Check",
];
const ROW_B = [
  "Format Verifier",
  "Citations",
  "Research Search",
  "Writing Analysis",
  "Document Compare",
];

/**
 * Chapter Index — two rows of giant chapter words that drift
 * horizontally *with your scroll* (scrub-linked, no auto-loop).
 * Alternating solid / outlined words with gold-dot separators.
 */
export default function IndexRail() {
  const rootRef = useRef<HTMLDivElement>(null);
  const aRef = useRef<HTMLDivElement>(null);
  const bRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const root = rootRef.current;
    if (!root || !motionOK()) return;

    const ctx = gsap.context(() => {
      gsap.fromTo(
        aRef.current,
        { x: "4%" },
        {
          x: "-34%",
          ease: "none",
          scrollTrigger: { trigger: root, start: "top bottom", end: "bottom top", scrub: 0.5 },
        }
      );
      gsap.fromTo(
        bRef.current,
        { x: "-34%" },
        {
          x: "4%",
          ease: "none",
          scrollTrigger: { trigger: root, start: "top bottom", end: "bottom top", scrub: 0.5 },
        }
      );
    }, root);

    return () => ctx.revert();
  }, []);

  const rowContent = (items: string[], reverseOutline: boolean) => (
    <div
      className="flex w-max items-center gap-10 whitespace-nowrap will-change-transform"
      aria-hidden="true"
    >
      {[...items, ...items].map((t, j) => {
        const outline = (j % 2 === 0) !== reverseOutline;
        return (
          <span key={`${t}-${j}`} className="flex items-center gap-10">
            <span
              className={`display text-[clamp(2rem,5vw,4.25rem)] font-extrabold tracking-tight ${
                outline
                  ? "text-transparent [-webkit-text-stroke:1.5px_var(--c-border)]"
                  : "text-[var(--c-ink)] opacity-90"
              }`}
            >
              {t}
            </span>
            <span className="gold-dot h-2 w-2 flex-shrink-0 rounded-full" />
          </span>
        );
      })}
    </div>
  );

  return (
    <section
      ref={rootRef}
      className="ink-chapter overflow-hidden border-y border-[var(--c-border)] py-16"
      aria-label="Tool index"
    >
      <div className="mb-10 flex items-center gap-4 px-6 lg:px-12">
        <span className="folio-num">§</span>
        <span className="scene-label">the complete manuscript kit</span>
        <div className="hairline flex-1" />
        <span className="scene-label hidden sm:inline">ten instruments · one record</span>
      </div>

      <div ref={aRef}>{rowContent(ROW_A, false)}</div>
      <div className="h-5" />
      <div ref={bRef}>{rowContent(ROW_B, true)}</div>
    </section>
  );
}
