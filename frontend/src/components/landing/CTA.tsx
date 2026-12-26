import { Link } from "react-router-dom";
import Reveal from "@/components/motion/Reveal";
import Magnetic from "@/components/motion/Magnetic";
import AmbientField from "@/components/effects/AmbientField";

export default function CTA() {
  return (
    <section className="ink-chapter relative overflow-hidden border-t border-[var(--c-border)] py-24 md:py-32" aria-label="Get started">
      {/* Ambient knowledge field */}
      <AmbientField className="pointer-events-none absolute inset-0 h-full w-full opacity-70" density={40} />
      {/* Aurora atmosphere + ink pebbles */}
      <div className="pointer-events-none absolute inset-0 overflow-hidden" aria-hidden="true">
        <div className="aurora absolute inset-0 opacity-70" />
        <div className="blot-slow absolute left-[14%] top-[18%] h-16 w-24 bg-gradient-to-br from-[#c97b5a] to-[#8f5638] shadow-[0_20px_50px_rgba(201,123,90,0.3)]" />
        <div className="blot absolute right-[12%] bottom-[16%] h-12 w-20 bg-gradient-to-br from-[#3d7bff] to-[#214fe0] opacity-75 shadow-[0_16px_40px_rgba(61,123,255,0.3)]" />
      </div>

      <div className="relative mx-auto max-w-3xl px-6 text-center">
        <Reveal>
          <span className="scene-label mb-6 inline-flex items-center gap-2">
            <span className="status-pulse" /> ready when you are
          </span>
          <h2 className="display display-lg text-[var(--c-ink)]">
            Give your work <span className="text-[var(--c-accent)]">a defense.</span>
          </h2>
          <p className="mx-auto mt-5 max-w-[46ch] text-[15px] leading-relaxed text-[var(--c-muted)]">
            Join researchers, students, and institutions who verify before they submit.
          </p>
        </Reveal>

        <Reveal delay={0.12}>
          <div className="mt-9 flex flex-wrap items-center justify-center gap-3">
            <Magnetic>
              <Link
                to="/register"
                className="pill glare"
              >
                Create free account <span aria-hidden="true">→</span>
              </Link>
            </Magnetic>
            <Link
              to="/login"
              className="rounded-xl border border-[var(--c-border)] px-8 py-4 text-sm font-semibold text-[var(--c-ink)] transition-colors hover:border-[var(--c-accent)]"
            >
              Sign in
            </Link>
          </div>
          <p className="mt-5 font-mono text-[11px] tracking-wider text-[var(--c-muted)]">
            free forever on starter · no credit card
          </p>
        </Reveal>
      </div>

      {/* Signal thread into footer */}
      <div className="absolute bottom-0 left-1/2 h-16 w-px -translate-x-1/2" aria-hidden="true">
        <div className="grad-rule-v h-full w-full" />
      </div>
    </section>
  );
}
