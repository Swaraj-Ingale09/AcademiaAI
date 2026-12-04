import { Link } from "react-router-dom";
import Reveal from "@/components/motion/Reveal";
import Stagger, { StaggerItem } from "@/components/motion/Stagger";

const PLANS = [
  {
    name: "Free",
    price: "$0",
    features: ["50 scans/month", "Basic paraphrasing", "Grammar check", "3 format standards", "Community support"],
    cta: "Get started",
    popular: false,
  },
  {
    name: "Pro",
    price: "$19",
    period: "/mo",
    features: ["Unlimited scans", "10 paraphrase modes", "AI Humanizer", "9 format standards", "Citation manager", "Priority support", "API access"],
    cta: "Start Pro trial",
    popular: true,
  },
  {
    name: "Enterprise",
    price: "$99",
    period: "/mo",
    features: ["Everything in Pro", "Team accounts (50+)", "Custom integrations", "Dedicated support", "SLA guarantee", "White-label option", "Bulk processing"],
    cta: "Contact sales",
    popular: false,
  },
];

export default function Pricing() {
  return (
    <section id="pricing" className="ink-chapter relative py-24 md:py-32" aria-label="Pricing">
      <div className="mx-auto max-w-[1440px] px-6 lg:px-12">
        <div className="mb-14 text-center">
          <div className="mb-4 flex items-center justify-center gap-3">
            <span className="folio-num">06</span>
            <span className="scene-label">pricing</span>
          </div>
          <Reveal>
            <h2 className="display display-lg text-[var(--c-ink)]">
              Start free, <span className="text-[var(--c-accent)]">scale on proof.</span>
            </h2>
          </Reveal>
          <Reveal delay={0.1}>
            <p className="mt-4 text-[15px] text-[var(--c-muted)]">
              No card required. Upgrade when your workflow demands more.
            </p>
          </Reveal>
        </div>

        <Stagger className="grid items-stretch gap-5 md:grid-cols-3" stagger={0.1}>
          {PLANS.map((plan) => (
            <StaggerItem key={plan.name} className="h-full">
              <div
                className={`relative flex h-full flex-col rounded-2xl p-8 ${
                  plan.popular
                    ? "glass-float ring-1 ring-[var(--c-accent)]"
                    : "glass-surface"
                }`}
              >
                {plan.popular && (
                  <span className="absolute -top-3 left-1/2 -translate-x-1/2 rounded-full bg-[var(--c-accent)] px-3.5 py-1 font-mono text-[10px] font-bold uppercase tracking-widest text-white shadow-[0_0_20px_rgba(61,123,255,0.45)]">
                    most popular
                  </span>
                )}

                <div className="mb-6">
                  <div className="scene-label mb-2">{plan.name.toLowerCase()}</div>
                  <div className="flex items-end gap-1">
                    <span className="display text-5xl font-extrabold tracking-tight text-[var(--c-ink)]">
                      {plan.price}
                    </span>
                    {plan.period && (
                      <span className="mb-1.5 font-mono text-[13px] text-[var(--c-muted)]">{plan.period}</span>
                    )}
                  </div>
                </div>

                <div className="hairline mb-6" />

                <ul className="mb-8 flex-1 space-y-3">
                  {plan.features.map((f) => (
                    <li key={f} className="flex items-center gap-3 text-[13px] text-[var(--c-muted)]">
                      <span
                        className={`flex h-5 w-5 flex-shrink-0 items-center justify-center rounded-full text-[10px] ${
                          plan.popular
                            ? "bg-[color-mix(in_oklab,var(--c-accent)_22%,transparent)] text-[var(--c-accent)]"
                            : "bg-[color-mix(in_oklab,var(--c-gold)_18%,transparent)] text-[var(--c-gold)]"
                        }`}
                      >
                        ✓
                      </span>
                      {f}
                    </li>
                  ))}
                </ul>

                <Link
                  to="/register"
                  className={`block rounded-xl px-5 py-3 text-center text-[13px] font-semibold transition-all duration-300 ${
                    plan.popular
                      ? "bg-[var(--c-accent)] text-white shadow-[0_0_24px_rgba(61,123,255,0.4)] hover:shadow-[0_0_36px_rgba(61,123,255,0.55)]"
                      : "border border-[var(--c-border)] text-[var(--c-ink)] hover:border-[var(--c-accent)]"
                  }`}
                >
                  {plan.cta}
                </Link>
              </div>
            </StaggerItem>
          ))}
        </Stagger>

        <Reveal delay={0.2}>
          <p className="mt-8 text-center font-mono text-[12px] text-[var(--c-muted)]">
            14-day money-back guarantee · cancel anytime
          </p>
        </Reveal>
      </div>
    </section>
  );
}
