import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { motion, useScroll, useSpring } from "framer-motion";
import { EXPO_OUT, entranceDelay } from "@/lib/cinematic";
import Magnetic from "@/components/motion/Magnetic";
import { useAuthStore } from "@/stores/authStore";

const LINKS = [
  { label: "Manifesto", href: "#manifesto" },
  { label: "Tools", href: "#tools" },
  { label: "Process", href: "#process" },
  { label: "Pricing", href: "#pricing" },
];

export default function Nav() {
  const [scrolled, setScrolled] = useState(false);
  const { scrollYProgress } = useScroll();
  const progress = useSpring(scrollYProgress, { stiffness: 90, damping: 24, mass: 0.4 });

  /* Signed in → no "Sign in" link; "Get started" opens the dashboard.
     Primitive selector: auth loading/user churn never re-renders the nav. */
  const isAuthed = useAuthStore((s) => Boolean(s.tokens || s.user));

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 24);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  return (
    <motion.nav
      initial={{ opacity: 0, y: -16 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: 1.7 * entranceDelay(1), duration: 0.7, ease: EXPO_OUT }}
      className={`fixed inset-x-0 top-0 z-50 transition-all duration-500 ${
        // Unscrolled = parked over the (ink) hero, so adopt the chapter
        // palette: with the global light tokens the logo was #161616 on
        // #0b0e18 — a 1.04:1 contrast ratio, i.e. invisible.
        scrolled
          ? "glass-veil border-b border-[var(--c-border)]"
          : "ink-tokens border-b border-transparent"
      }`}
      aria-label="Main navigation"
    >
      <div className="mx-auto flex max-w-[1440px] items-center justify-between px-6 py-3.5 lg:px-12">
        {/* Brand */}
        <a href="#" className="flex items-center gap-2.5">
          <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-[var(--c-accent)] shadow-[0_0_16px_rgba(125,101,68,0.45)]">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="#ffffff" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
              <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2" />
            </svg>
          </span>
          <span className="display text-[15px] font-extrabold tracking-tight text-[var(--c-ink)]">
            Academia<span className="text-[var(--c-accent)]">AI</span>
          </span>
        </a>

        {/* Links */}
        <div className="hidden items-center gap-7 md:flex">
          {LINKS.map((l) => (
            <a
              key={l.label}
              href={l.href}
              className="text-[13px] font-medium text-[var(--c-muted)] transition-colors hover:text-[var(--c-ink)]"
            >
              {l.label}
            </a>
          ))}
        </div>

        {/* CTAs */}
        <div className="flex items-center gap-2.5">
          {!isAuthed && (
            <Link
              to="/login"
              className="hidden px-3 py-2 text-[13px] font-medium text-[var(--c-muted)] transition-colors hover:text-[var(--c-ink)] sm:block"
            >
              Sign in
            </Link>
          )}
          <Magnetic strength={0.25}>
            <Link
              to={isAuthed ? "/dashboard" : "/register"}
              className="rounded-full bg-[var(--c-accent)] px-4 py-2 text-[13px] font-semibold text-white transition-shadow hover:shadow-[0_0_20px_rgba(125,101,68,0.5)]"
            >
              Get started
            </Link>
          </Magnetic>
        </div>
      </div>

      {/* Scroll progress as a signal thread under the bar */}
      <motion.div
        className="grad-rule absolute inset-x-0 bottom-0 h-px origin-left"
        style={{ scaleX: progress }}
        aria-hidden="true"
      />
    </motion.nav>
  );
}
