import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

const LINKS = [
  { label: "The sweep", href: "#sweep" },
  { label: "Provenance", href: "#provenance" },
  { label: "Instruments", href: "#tools" },
];

/**
 * Chamber console nav. A hairline bar that gains a surface once you leave
 * the hero, so the sheet underneath never fights it for contrast.
 */
export default function Nav() {
  const [scrolled, setScrolled] = useState(false);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 24);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  return (
    <nav
      className={`fixed inset-x-0 top-0 z-50 transition-all duration-300 ${
        scrolled
          ? "border-b border-[#2A2440] bg-[#0A0813]/85 backdrop-blur-xl"
          : "border-b border-transparent"
      }`}
      aria-label="Main navigation"
    >
      <div className="mx-auto flex max-w-[1240px] items-center justify-between px-6 py-4 lg:px-12">
        <Link to="/" className="group flex items-center gap-3">
          <span className="relative flex h-8 w-8 items-center justify-center rounded-lg border border-[#2A2440] bg-[#14111F] transition-shadow duration-300 group-hover:shadow-[0_0_20px_rgba(108,75,255,0.45)]">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <rect x="5" y="3" width="14" height="18" rx="1.5" stroke="#EFEDF7" strokeWidth="1.8" />
              <path d="M8 8h8M8 11.5h8M8 15h5" stroke="#EFEDF7" strokeWidth="1.4" strokeLinecap="round" opacity="0.55" />
              <path d="M2.5 12h19" stroke="#6C4BFF" strokeWidth="1.8" strokeLinecap="round" />
            </svg>
          </span>
          <span className="p-display text-[19px] text-[#EFEDF7]">
            Academia<span className="italic text-[#8E75FF]">AI</span>
          </span>
        </Link>

        <div className="hidden items-center gap-8 md:flex">
          {LINKS.map((l) => (
            <a
              key={l.label}
              href={l.href}
              className="text-[14px] text-[#9690B4] transition-colors hover:text-[#EFEDF7]"
            >
              {l.label}
            </a>
          ))}
        </div>

        <div className="flex items-center gap-2">
          <Link
            to="/login"
            className="hidden px-3 py-2 text-[14px] text-[#9690B4] transition-colors hover:text-[#EFEDF7] sm:block"
          >
            Sign in
          </Link>
          <Link to="/register" className="p-btn !px-5 !py-2.5 !text-[13px]">
            Get started
          </Link>
        </div>
      </div>
    </nav>
  );
}
