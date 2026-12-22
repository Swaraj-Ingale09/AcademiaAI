import { useRef, useState } from "react";
import {
  motion,
  useScroll,
  useTransform,
  useMotionValueEvent,
  useReducedMotion,
  AnimatePresence,
  type MotionValue,
} from "framer-motion";

/* ────────────────────────────────────────────────────────────────
   THE JOURNEY — one sheet of paper through six light conditions.
   retrieve → scan → understand → work → verify → seal
   A sticky stage stays pinned while chapter copy passes over it;
   one scroll value drives the daylight, the beam, the constellation,
   the rewrite, the stamps and the final origami fold.
   ──────────────────────────────────────────────────────────────── */

const CHAPTERS = [
  {
    n: "01", word: "Retrieve", light: "#6E88AD", lightName: "morning slate",
    side: "l", sheetX: "9%",
    copy: "Drop a file or paste the draft. It leaves the stream and lands on the proving table — every paragraph, citation and claim accounted for.",
    stat: "stream · 1,284,902 documents",
  },
  {
    n: "02", word: "Scan", light: "#4A8C7C", lightName: "noon mercury",
    side: "r", sheetX: "-9%",
    copy: "One pass, billions of sources. Matched passages light up in the margin with evidence you can open line by line.",
    stat: "beam · 100% · 1,284,902 sources",
  },
  {
    n: "03", word: "Understand", light: "#65579B", lightName: "violet dusk",
    side: "l", sheetX: "9%",
    copy: "Meaning lifts off the page. Claims, sources and citations connect into a map — nothing is checked until it is understood.",
    stat: "map · 41 claims · 14 links",
  },
  {
    n: "04", word: "AI work", light: "#A65B35", lightName: "amber heat",
    side: "r", sheetX: "-9%",
    copy: "Humanize, paraphrase, correct. Every change is made in place and shown to you as a diff — never behind a curtain.",
    stat: "rewrite · 12 edits · diff on",
  },
  {
    n: "05", word: "Verify", light: "#4E775B", lightName: "green proof",
    side: "l", sheetX: "9%",
    copy: "AI signals, grammar, format and citations are scanned again and scored. Passes stamp into the margin; failures stay visible.",
    stat: "pass 3 · flag 1 · re-scan clean",
  },
  {
    n: "06", word: "Final draft", light: "#6C4BFF", lightName: "sealed",
    side: "r", sheetX: "-9%",
    copy: "Fold it, seal it, export the report. One proven document you can submit and defend.",
    stat: "sealed · report ready",
    cta: true,
  },
];

const N = CHAPTERS.length;
const STEP = 1 / (N - 1);

/** Plateau: value holds around each chapter centre, glides across the gap. */
function plateau(values: string[]): { stops: number[]; out: string[] } {
  const stops: number[] = [];
  const out: string[] = [];
  values.forEach((v, i) => {
    const a = Math.max(0, (i - 0.3) * STEP);
    const b = Math.min(1, (i + 0.3) * STEP);
    if (stops.length === 0) { stops.push(0); out.push(v); }
    stops.push(a, b); out.push(v, v);
    if (i === N - 1 && b < 1) { stops.push(1); out.push(v); }
  });
  return { stops, out };
}

const LIGHT = plateau(CHAPTERS.map((c) => c.light));
const SHEET_X = plateau(CHAPTERS.map((c) => c.sheetX));

const GHOSTS = [
  { l: "6%", t: "16%", w: 74, h: 96, r: -8 },
  { l: "18%", t: "62%", w: 62, h: 80, r: 6 },
  { l: "30%", t: "10%", w: 56, h: 72, r: -3 },
  { l: "70%", t: "14%", w: 78, h: 100, r: 7 },
  { l: "84%", t: "56%", w: 64, h: 84, r: -6 },
  { l: "12%", t: "38%", w: 50, h: 66, r: 11 },
  { l: "76%", t: "34%", w: 54, h: 70, r: -10 },
  { l: "46%", t: "74%", w: 68, h: 88, r: 4 },
  { l: "58%", t: "8%", w: 48, h: 62, r: -12 },
  { l: "90%", t: "26%", w: 52, h: 68, r: 9 },
  { l: "4%", t: "74%", w: 66, h: 86, r: -5 },
  { l: "40%", t: "4%", w: 44, h: 58, r: 8 },
];

const REWRITES = [
  { top: "21%", from: "utilize", to: "use" },
  { top: "33%", from: "a lot of", to: "much" },
  { top: "45%", from: "In conclusion,", to: "Ultimately," },
];

const STAMPS = [
  { cls: "p-stamp-pass", label: "pass · similarity", pos: "-top-3.5 right-2", d: 0 },
  { cls: "p-stamp-pass", label: "pass · format", pos: "-bottom-3.5 left-4", d: 1 },
  { cls: "p-stamp-fail", label: "flag · ai 2%", pos: "top-[42%] -right-4", d: 2 },
];

const NODES = [
  { x: "14%", y: 40, d: 0.2 },
  { x: "52%", y: 24, d: 0.3 },
  { x: "86%", y: 44, d: 0.4 },
  { x: "30%", y: 8, d: 0.5 },
  { x: "70%", y: 6, d: 0.6 },
  { x: "8%", y: -14, d: 0.68 },
  { x: "58%", y: -18, d: 0.76 },
];

const ROWS = [92, 100, 78, 96, 88, 64, 94, 72];

/** Local 0→1 progress of one chapter (clamped at both ends). */
function useChapterT(progress: MotionValue<number>, i: number) {
  const from = Math.max(0, (i - 0.5) * STEP);
  const to = Math.min(1, (i + 0.5) * STEP);
  return useTransform(progress, [from, to], [0, 1]);
}

export default function Journey() {
  const wrapRef = useRef<HTMLDivElement>(null);
  const reduce = useReducedMotion();
  const { scrollYProgress } = useScroll({ target: wrapRef, offset: ["start start", "end end"] });
  const [active, setActive] = useState(0);

  useMotionValueEvent(scrollYProgress, "change", (v) => {
    const i = Math.min(N - 1, Math.max(0, Math.round(v / STEP)));
    setActive((prev) => (prev === i ? prev : i));
  });

  const lightColor = useTransform(scrollYProgress, LIGHT.stops, LIGHT.out);
  const lightAlpha = useTransform(scrollYProgress, [0, 1], [0.14, 0.22]);

  /* sheet choreography */
  const t0 = useChapterT(scrollYProgress, 0);
  const sheetScale = useTransform(t0, [0, 0.55], [0.6, 1]);
  const sheetOpacity = useTransform(t0, [0, 0.4], [0, 1]);
  const sheetY = useTransform(t0, [0, 0.55], [120, 0]);
  const sheetX = useTransform(scrollYProgress, SHEET_X.stops, SHEET_X.out);

  const chapter = CHAPTERS[active];

  return (
    <section id="journey" ref={wrapRef} className="p-journey p-stage" aria-label="One document, six lights">
      {/* ── Sticky stage ── */}
      <div className="p-sticky">
        <motion.div
          className="p-daylight"
          style={{ "--p-light": lightColor, "--p-light-a": lightAlpha } as React.CSSProperties}
        />

        {/* giant chapter word — a watermark the sheet sits in front of */}
        <div className="pointer-events-none absolute inset-x-0 top-[14%] z-0 hidden justify-center md:flex" aria-hidden="true">
          <AnimatePresence mode="wait">
            <motion.span
              key={chapter.n}
              initial={{ opacity: 0, y: 24 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -24 }}
              transition={{ duration: 0.45, ease: [0.16, 1, 0.3, 1] }}
              className="p-giant"
            >
              {chapter.word}
            </motion.span>
          </AnimatePresence>
        </div>

        {/* left progress rail */}
        <div className="p-rail" aria-hidden="true">
          {CHAPTERS.map((c, i) => (
            <span key={c.n} className={`p-rail-dot ${i === active ? "on" : ""}`} />
          ))}
        </div>

        {/* stage telemetry */}
        <div className="absolute right-6 top-24 z-10 hidden flex-col items-end gap-1.5 text-right md:flex lg:right-14" aria-hidden="true">
          <AnimatePresence mode="wait">
            <motion.span
              key={chapter.n}
              initial={{ opacity: 0, y: -6 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: 6 }}
              className="p-tele"
            >
              {chapter.stat}
            </motion.span>
          </AnimatePresence>
          <span className="p-tele flex items-center gap-2" style={{ color: chapter.light }}>
            <span className="inline-block h-1.5 w-1.5 rounded-full" style={{ background: chapter.light }} />
            light · {chapter.lightName}
          </span>
        </div>

        {/* ── The sheet + its instruments ── */}
        <motion.div className="absolute inset-0 flex items-center justify-center" style={{ x: sheetX }}>
          <motion.div
            className="relative"
            style={{
              opacity: sheetOpacity,
              scale: reduce ? 1 : sheetScale,
              y: reduce ? 0 : sheetY,
              perspective: 1400,
            }}
          >
            <GhostField t0={t0} />

            <div className="p-sheet relative h-[46vh] max-h-[440px] min-h-[300px] w-[min(340px,74vw)] overflow-hidden p-6">
              <div className="mb-4 flex items-center justify-between">
                <span className="p-mono text-[9px] uppercase tracking-[0.18em] text-[#5E584E]">manuscript · v3</span>
                <span className="p-mono text-[9px] tracking-[0.14em] text-[#5E584E]">/01</span>
              </div>

              <Lines progress={scrollYProgress} />
              <Rewrites progress={scrollYProgress} />
              <FoldSeal progress={scrollYProgress} />
            </div>

            <ScanBeam progress={scrollYProgress} />
            <Constellation progress={scrollYProgress} />
            <Stamps progress={scrollYProgress} />
          </motion.div>
        </motion.div>
      </div>

      {/* ── Passing chapters (copy over the pinned stage) ── */}
      <div className="p-chapters">
        {CHAPTERS.map((c, i) => (
          <ChapterCopy key={c.n} progress={scrollYProgress} index={i} chapter={c} />
        ))}
      </div>
    </section>
  );
}

/* ── 01 · ghost sheets: the stream the draft is pulled from ── */
function GhostField({ t0 }: { t0: MotionValue<number> }) {
  const opacity = useTransform(t0, [0.15, 0.62], [0.9, 0]);
  const spread = useTransform(t0, [0, 0.62], [1, 1.7]);
  return (
    <motion.div
      className="pointer-events-none absolute -inset-[46%] origin-center"
      style={{ opacity, scale: spread }}
      aria-hidden="true"
    >
      {GHOSTS.map((g, i) => (
        <span
          key={i}
          className="p-ghost absolute block"
          style={{
            left: g.l, top: g.t, width: g.w, height: g.h,
            transform: `rotate(${g.r}deg)`,
          }}
        />
      ))}
    </motion.div>
  );
}

/* ── A single line of text on the sheet ── */
function Line({ t1, width }: { t1: MotionValue<number>; width: number }) {
  const idx = ROWS.indexOf(width);
  const h = useTransform(t1, [0.12 + idx * 0.085, 0.22 + idx * 0.085], [0, 1]);
  const bg = useTransform(h, [0, 1], ["#17140F", "#8A6E33"]);
  const op = useTransform(h, [0, 1], [0.7, 1]);
  return <motion.span className="p-line block" style={{ width: `${width}%`, backgroundColor: bg, opacity: op }} />;
}

/* ── The text on the sheet — brightens under the beam, lifts when understood ── */
function Lines({ progress }: { progress: MotionValue<number> }) {
  const t1 = useChapterT(progress, 1);
  const t2 = useChapterT(progress, 2);
  const t3 = useChapterT(progress, 3);

  const groupY = useTransform(t2, [0.1, 0.55], [0, -14]);
  const groupOpacity = useTransform(
    progress,
    [0.12, 0.22, (2 - 0.3) * STEP, (2 + 0.2) * STEP, (3 + 0.1) * STEP],
    [1, 1, 0.12, 0.12, 0.85]
  );
  const emberTint = useTransform(t3, [0.1, 0.45], [0, 1]);

  return (
    <motion.div className="relative flex flex-col gap-[10px]" style={{ y: groupY, opacity: groupOpacity }} aria-hidden="true">
      {ROWS.map((w) => (
        <Line key={w} t1={t1} width={w} />
      ))}
      <motion.span
        className="pointer-events-none absolute -inset-2 rounded bg-[#A65B35]/10"
        style={{ opacity: emberTint }}
        aria-hidden="true"
      />
    </motion.div>
  );
}

/* ── 02 · the reading beam sweeps the page ── */
function ScanBeam({ progress }: { progress: MotionValue<number> }) {
  const t1 = useChapterT(progress, 1);
  const top = useTransform(t1, [0.08, 0.92], ["6%", "96%"]);
  const opacity = useTransform(t1, [0, 0.1, 0.9, 1], [0, 1, 1, 0]);
  return <motion.span className="p-beam" style={{ top, opacity }} aria-hidden="true" />;
}

/* ── A single semantic node ── */
function Node({ t2, x, y, d }: { t2: MotionValue<number>; x: string; y: number; d: number }) {
  const scale = useTransform(t2, [d, d + 0.14], [0, 1]);
  return <motion.span className="p-node absolute block" style={{ left: x, top: `calc(50% + ${y}px)`, scale }} />;
}

/* ── 03 · text lifts into a semantic constellation ── */
function Constellation({ progress }: { progress: MotionValue<number> }) {
  const t2 = useChapterT(progress, 2);
  const opacity = useTransform(t2, [0.15, 0.42, 0.85, 1], [0, 1, 1, 0.15]);
  const draw = useTransform(t2, [0.3, 0.85], [1, 0]);
  const label = useTransform(t2, [0.5, 0.75], [0, 1]);

  return (
    <motion.div className="pointer-events-none absolute -top-[44%] left-0 h-[48%] w-full" style={{ opacity }} aria-hidden="true">
      <svg className="absolute inset-0 h-full w-full overflow-visible" viewBox="0 0 100 100" preserveAspectRatio="none">
        <motion.path
          className="p-thread"
          pathLength={1}
          strokeDasharray={1}
          style={{ strokeDashoffset: draw }}
          d="M14 76 L52 62 L86 80 M52 62 L30 48 M52 62 L70 46 M30 48 L8 30 M70 46 L58 28"
        />
      </svg>
      {NODES.map((n) => (
        <Node key={n.x} t2={t2} x={n.x} y={n.y} d={n.d} />
      ))}
      <motion.span
        className="p-mono absolute left-1/2 top-full mt-3 -translate-x-1/2 whitespace-nowrap text-[9px] uppercase tracking-[0.2em] text-[#65579B]"
        style={{ opacity: label }}
      >
        41 claims · 14 sources linked
      </motion.span>
    </motion.div>
  );
}

/* ── One word swap under ember heat ── */
function RewriteItem({ t3, item }: { t3: MotionValue<number>; item: (typeof REWRITES)[number] }) {
  const a = useTransform(t3, [0.18, 0.3], [1, 0]);
  const b = useTransform(t3, [0.24, 0.38], [0, 1]);
  return (
    <span className="p-mono absolute block text-[11px]" style={{ top: item.top, left: 40 }}>
      <motion.span
        className="absolute whitespace-nowrap bg-[#FBF9F4] pr-1 text-[#5E584E] line-through decoration-[#A65B35]/70"
        style={{ opacity: a }}
      >
        {item.from}
      </motion.span>
      <motion.span className="whitespace-nowrap bg-[#FBF9F4] pr-1 font-medium text-[#8E4C2C]" style={{ opacity: b }}>
        {item.to}
      </motion.span>
    </span>
  );
}

/* ── 04 · words rewrite in place ── */
function Rewrites({ progress }: { progress: MotionValue<number> }) {
  const t3 = useChapterT(progress, 3);
  const opacity = useTransform(t3, [0.1, 0.25, 0.9, 1], [0, 1, 1, 0]);
  return (
    <motion.div className="absolute inset-0" style={{ opacity }} aria-hidden="true">
      {REWRITES.map((r) => (
        <RewriteItem key={r.from} t3={t3} item={r} />
      ))}
    </motion.div>
  );
}

/* ── One verification stamp ── */
function Stamp({ t4, item }: { t4: MotionValue<number>; item: (typeof STAMPS)[number] }) {
  const start = 0.2 + item.d * 0.13;
  const scale = useTransform(t4, [start, start + 0.14], [1.5, 1]);
  const opacity = useTransform(t4, [start, start + 0.14], [0, 1]);
  const rotate = useTransform(t4, [start, start + 0.14], [-16, -6]);
  return (
    <motion.span className={`p-stamp absolute ${item.pos}`} style={{ opacity, scale, rotate }}>
      {item.label}
    </motion.span>
  );
}

/* ── 05 · verification stamps hit the margin ── */
function Stamps({ progress }: { progress: MotionValue<number> }) {
  const t4 = useChapterT(progress, 4);
  const opacity = useTransform(t4, [0.1, 0.25, 0.9, 1], [0, 1, 1, 0]);
  return (
    <motion.div className="pointer-events-none absolute inset-0" style={{ opacity }} aria-hidden="true">
      {STAMPS.map((s) => (
        <Stamp key={s.label} t4={t4} item={s} />
      ))}
    </motion.div>
  );
}

/* ── 06 · the page folds shut and takes the seal ── */
function FoldSeal({ progress }: { progress: MotionValue<number> }) {
  const t5 = useChapterT(progress, 5);
  const fold = useTransform(t5, [0.14, 0.58], [0, -178]);
  const sealO = useTransform(t5, [0.56, 0.72], [0, 1]);
  const sealS = useTransform(t5, [0.56, 0.74], [1.7, 1]);
  const sealR = useTransform(t5, [0.56, 0.74], [-38, -12]);
  const wrapO = useTransform(t5, [0.05, 0.14], [0, 1]);

  return (
    <motion.div className="absolute inset-0" style={{ opacity: wrapO }} aria-hidden="true">
      {/* the right half closes over the left, like shutting a book */}
      <motion.div
        className="absolute right-0 top-0 h-full w-1/2 origin-left"
        style={{
          transformStyle: "preserve-3d",
          rotateY: fold,
          background: "linear-gradient(90deg,#FBF9F4,#F2EDE4)",
          borderLeft: "1px solid rgba(0,0,0,0.12)",
          boxShadow: "6px 0 18px rgba(0,0,0,0.18)",
        }}
      />
      {/* the proof seal */}
      <motion.div
        className="absolute left-1/4 top-1/2 flex h-24 w-24 -translate-x-1/2 -translate-y-1/2 flex-col items-center justify-center rounded-full"
        style={{
          opacity: sealO, scale: sealS, rotate: sealR,
          background: "radial-gradient(circle at 32% 28%, #EFDCAE 0%, #CBA35B 58%, #9A7733 100%)",
          boxShadow: "0 0 0 3px rgba(203,163,91,0.35), 0 10px 30px rgba(203,163,91,0.4), inset 0 2px 6px rgba(255,255,255,0.5)",
          border: "2px dashed rgba(23,20,15,0.35)",
        }}
      >
        <span className="p-mono text-[8px] font-semibold uppercase tracking-[0.22em] text-[#4A3714]">proven</span>
        <span className="p-display text-[19px] leading-none text-[#17140F]">AcademiaAI</span>
        <span className="p-mono mt-0.5 text-[7px] uppercase tracking-[0.18em] text-[#59461F]">v3 · sealed</span>
      </motion.div>
    </motion.div>
  );
}

/* ── The copy that passes over the stage ── */
function ChapterCopy({
  progress,
  index,
  chapter,
}: {
  progress: MotionValue<number>;
  index: number;
  chapter: (typeof CHAPTERS)[number];
}) {
  const t = useChapterT(progress, index);
  const opacity = useTransform(t, [0, 0.15], [0, 1]);
  const y = useTransform(t, [0, 1], [46, -46]);

  return (
    <div className="p-chapter">
      <motion.div className="p-chapter-copy" style={{ opacity }}>
        <motion.div className={chapter.side === "l" ? "p-copy-l" : "p-copy-r"} style={{ y }}>
          <p className="p-eyebrow mb-4 flex items-center gap-3">
            <span className="h-px w-6" style={{ background: chapter.light }} aria-hidden="true" />
            ch {chapter.n} · {chapter.word}
          </p>
          <h2 className="p-display mb-4 text-[clamp(1.7rem,3vw,2.4rem)] leading-tight text-[#EFEDF7]">
            {chapter.word}
          </h2>
          <p className="max-w-[38ch] text-[15px] leading-[1.7] text-[#9690B4]">{chapter.copy}</p>
          <p className="p-tele mt-5" style={{ color: chapter.light }}>{chapter.stat}</p>

          {chapter.cta && (
            <a href="#tools" className="p-btn mt-7 inline-flex">
              Open the instruments <span aria-hidden="true">→</span>
            </a>
          )}
        </motion.div>
      </motion.div>
    </div>
  );
}
