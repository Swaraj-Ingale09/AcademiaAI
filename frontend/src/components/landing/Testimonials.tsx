import Reveal from "@/components/motion/Reveal";
import Stagger, { StaggerItem } from "@/components/motion/Stagger";

const TESTIMONIALS = [
  {
    name: "Dr. Sarah Chen",
    role: "Professor, MIT",
    text: "The match explanations changed how our faculty reviews student drafts. Every flag comes with its evidence — no black box.",
    initials: "SC",
  },
  {
    name: "James Wilson",
    role: "PhD Candidate, Stanford",
    text: "The humanizer and paraphraser keep my voice intact. It feels like a writing studio, not a shortcut.",
    initials: "JW",
  },
  {
    name: "Priya Sharma",
    role: "Academic Director",
    text: "We deployed AcademiaAI across the department. Format verification alone recovered weeks of editorial time.",
    initials: "PS",
  },
];

export default function Testimonials() {
  return (
    <section id="testimonials" className="parchment relative py-24 md:py-32" aria-label="Testimonials">
      <div className="mx-auto max-w-[1440px] px-6 lg:px-12">
        <div className="mb-14 flex flex-col gap-6 md:flex-row md:items-end md:justify-between">
          <div>
            <div className="mb-4 flex items-center gap-3">
              <span className="folio-num">05</span>
              <span className="scene-label">field notes</span>
            </div>
            <Reveal>
              <h2 className="display display-lg max-w-[16ch] text-[var(--c-ink)]">
                Trusted where <span className="text-[var(--c-accent)]">stakes are highest.</span>
              </h2>
            </Reveal>
          </div>
          <Reveal delay={0.1}>
            <div className="flex items-center gap-3 rounded-full border border-[var(--c-border)] px-4 py-2">
              <span className="text-[var(--c-accent)]">★★★★★</span>
              <span className="font-mono text-[12px] text-[var(--c-muted)]">4.8 · 2,500+ reviews</span>
            </div>
          </Reveal>
        </div>

        <Stagger className="grid gap-4 md:grid-cols-3" stagger={0.1}>
          {TESTIMONIALS.map((t) => (
            <StaggerItem key={t.name} className="h-full">
              <figure className="glare glass-surface flex h-full flex-col rounded-2xl p-7">
                <span className="display mb-4 text-4xl leading-none text-[var(--c-accent)]">“</span>
                <blockquote className="flex-1 text-[14px] leading-relaxed text-[var(--c-muted)]">
                  {t.text}
                </blockquote>
                <figcaption className="mt-6 flex items-center gap-3 border-t border-[var(--c-border)] pt-5">
                  <span className="flex h-9 w-9 items-center justify-center rounded-full bg-[var(--c-accent)] font-mono text-[11px] font-bold text-white">
                    {t.initials}
                  </span>
                  <span>
                    <span className="block text-[13px] font-semibold text-[var(--c-ink)]">{t.name}</span>
                    <span className="block text-[12px] text-[var(--c-muted)]">{t.role}</span>
                  </span>
                </figcaption>
              </figure>
            </StaggerItem>
          ))}
        </Stagger>
      </div>
    </section>
  );
}
