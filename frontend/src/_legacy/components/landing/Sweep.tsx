import { useLayoutEffect, useRef } from "react";
import { useReducedMotion } from "framer-motion";
import { gsap } from "@/hooks/useCinema";

type State = "flag" | "clear";

const LINES: { text: string; state: State; note: string }[] = [
  { text: "Climate change has accelerated dramatically over the last century.", state: "clear", note: "no match" },
  { text: "Rising sea levels threaten coastal communities worldwide.", state: "flag", note: "matched · source 1" },
  { text: "Scientists recommend immediate reductions in carbon emissions.", state: "clear", note: "no match" },
  { text: "The consensus on anthropogenic warming remains overwhelming.", state: "flag", note: "matched · source 2" },
  { text: "Mitigation requires coordinated policy across industrial sectors.", state: "clear", note: "no match" },
  { text: "Adaptation must account for regional variation in exposure.", state: "clear", note: "no match" },
];

/**
 * THE SWEEP — the signature scroll effect.
 *
 * The section pins for two viewports and scroll progress drives a band of
 * light down the document. Text above the beam is developed: it resolves to
 * full ink and takes either a rose underline (matched) or a mint mark
 * (clean). Text below stays grey and undeveloped. The margin counter climbs
 * as each line resolves, and scrolling back un-resolves everything.
 *
 * The result is never hidden behind the animation — with motion disabled
 * every line renders in its final, fully legible state.
 */
export default function Sweep() {
  const rootRef = useRef<HTMLElement>(null);
  const sheetRef = useRef<HTMLDivElement>(null);
  const beamRef = useRef<HTMLSpanElement>(null);
  const matchedRef = useRef<HTMLSpanElement>(null);
  const clearedRef = useRef<HTMLSpanElement>(null);
  const meterRef = useRef<HTMLDivElement>(null);
  const reduce = useReducedMotion();

  useLayoutEffect(() => {
    if (reduce || !rootRef.current) return;

    const ctx = gsap.context(() => {
      const lines = gsap.utils.toArray<HTMLElement>(".u-line");

      // Initial state MUST be set before the timeline exists, otherwise the
      // scrub records whatever the DOM happened to hold as its start value.
      gsap.set(lines, { color: "#B9B2A2" });
      gsap.set(".u-mark", { scaleX: 0, transformOrigin: "left center" });

      const tl = gsap.timeline({
        scrollTrigger: {
          trigger: rootRef.current!,
          start: "top top",
          end: "+=200%",
          pin: true,
          scrub: 1.1,
          anticipatePin: 1,
          invalidateOnRefresh: true,
          onUpdate: (self) => {
            const n = Math.round(self.progress * LINES.length);
            const seen = LINES.slice(0, n);
            if (matchedRef.current) matchedRef.current.textContent = String(seen.filter((l) => l.state === "flag").length);
            if (clearedRef.current) clearedRef.current.textContent = String(seen.filter((l) => l.state === "clear").length);
            if (meterRef.current) meterRef.current.style.width = `${Math.round(self.progress * 100)}%`;
          },
        },
      });

      // The beam travels the full height of the sheet.
      tl.fromTo(
        beamRef.current,
        { yPercent: -12, autoAlpha: 0 },
        { yPercent: 112, autoAlpha: 1, ease: "none", duration: 1 },
        0
      );

      // Each line develops as the beam crosses its position.
      lines.forEach((line, i) => {
        const at = 0.06 + i * (0.88 / lines.length);
        const mark = line.querySelector<HTMLElement>(".u-mark");

        tl.to(line, { color: "#16131F", duration: 0.1, ease: "none" }, at);
        if (mark) tl.to(mark, { scaleX: 1, duration: 0.1, ease: "none" }, at);
      });
    }, rootRef);

    return () => ctx.revert();
  }, [reduce]);

  return (
    <section
      id="sweep"
      ref={rootRef}
      className="p-stage relative min-h-[100svh] overflow-hidden"
      aria-label="Watch a scan resolve a document"
    >
      <div className="mx-auto grid min-h-[100svh] max-w-[1240px] items-center gap-10 px-6 py-28 lg:grid-cols-12 lg:px-12">
        {/* ── Copy ── */}
        <div className="lg:col-span-4">
          <p className="p-eyebrow mb-5 flex items-center gap-3">
            <span className="h-px w-8 bg-[#6C4BFF]" aria-hidden="true" />
            Act one · the sweep
          </p>
          <h2 className="p-display text-[clamp(2rem,4vw,3.4rem)] leading-[1.04] tracking-[-0.025em] text-[#EFEDF7]">
            One beam reads the whole page.
          </h2>
          <p className="mt-6 max-w-[40ch] text-[17px] leading-[1.65] text-[#9690B4]">
            Scroll to drive the light down the document. Matched passages take a
            rose underline, clean passages take a mint mark, and the margin
            counts as each line resolves. Scroll back and it un-resolves.
          </p>

          <div className="mt-9 flex flex-wrap gap-8 border-t border-[#2A2440] pt-6">
            <div>
              <p className="p-mono text-[11px] text-[#9690B4]">matched</p>
              <p className="p-display mt-1 text-3xl text-[#FF4D6D]">
                <span ref={matchedRef}>0</span>
              </p>
            </div>
            <div>
              <p className="p-mono text-[11px] text-[#9690B4]">cleared</p>
              <p className="p-display mt-1 text-3xl text-[#2FD8A0]">
                <span ref={clearedRef}>0</span>
              </p>
            </div>
            <div>
              <p className="p-mono text-[11px] text-[#9690B4]">sources</p>
              <p className="p-display mt-1 text-3xl text-[#EFEDF7]">1.2B</p>
            </div>
          </div>

          {/* progress meter */}
          <div className="mt-7 h-px w-full bg-[#2A2440]" aria-hidden="true">
            <div ref={meterRef} className="h-px w-0 bg-[#6C4BFF]" />
          </div>
        </div>

        {/* ── The document under the beam ── */}
        <div className="lg:col-span-8" style={{ perspective: 1600 }}>
          <div
            ref={sheetRef}
            className="p-sheet relative mx-auto w-full max-w-[560px] p-8"
            style={{ transform: reduce ? undefined : "rotateY(-3deg)" }}
          >
            <div className="mb-6 flex items-center justify-between border-b border-[#DED7C4] pb-3">
              <span className="p-mono text-[11px] text-[#57526B]">manuscript · v3</span>
              <span className="p-mono text-[11px] text-[#57526B]">/01</span>
            </div>

            <div className="relative space-y-5">
              {LINES.map((l, i) => (
                <p
                  key={i}
                  className="u-line relative text-[15px] leading-[1.7]"
                  style={{ color: reduce ? "#16131F" : "#B9B2A2" }}
                >
                  {l.text}
                  <span
                    className="u-mark absolute -bottom-1 left-0 h-[2px] w-full origin-left"
                    style={{
                      background: l.state === "flag" ? "#FF4D6D" : "#2FD8A0",
                      transform: reduce ? undefined : "scaleX(0)",
                    }}
                    aria-hidden="true"
                  />
                  <span className="p-mono ml-2 text-[10px]" style={{ color: "#57526B" }}>
                    {l.note}
                  </span>
                </p>
              ))}
            </div>

            {/* the beam */}
            {!reduce && (
              <span
                ref={beamRef}
                className="u-beam pointer-events-none absolute inset-x-[-8%] top-0 h-[110px] opacity-0"
                aria-hidden="true"
              />
            )}
          </div>
        </div>
      </div>
    </section>
  );
}
