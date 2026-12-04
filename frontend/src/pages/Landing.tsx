import { useEffect } from "react";
import Nav from "@/components/landing/Nav";
import Hero from "@/components/landing/Hero";
import Manifesto from "@/components/landing/Manifesto";
import IndexRail from "@/components/landing/IndexRail";
import Features from "@/components/landing/Features";
import Process from "@/components/landing/Process";
import Telemetry from "@/components/landing/Telemetry";
import Testimonials from "@/components/landing/Testimonials";
import Pricing from "@/components/landing/Pricing";
import CTA from "@/components/landing/CTA";
import Footer from "@/components/landing/Footer";

const structuredData = {
  "@context": "https://schema.org",
  "@type": "SoftwareApplication",
  name: "AcademiaAI",
  applicationCategory: "EducationalApplication",
  operatingSystem: "Web",
  description:
    "AI-powered academic integrity platform for plagiarism detection, AI content detection, grammar checking, paraphrasing, format verification, and citation management.",
  url: "https://academiaai.com",
  offers: { "@type": "AggregateOffer", lowPrice: "0", highPrice: "99", priceCurrency: "USD", offerCount: 3 },
  aggregateRating: { "@type": "AggregateRating", ratingValue: "4.8", ratingCount: "2500" },
};

/**
 * Chapter rhythm: ink ↔ parchment, like chapters of a manuscript.
 *   ink        — hero, index rail, process, telemetry, pricing, cta
 *   parchment  — manifesto, features, testimonials (paper chapters)
 */
export default function Landing() {
  useEffect(() => {
    document.title = "AcademiaAI — Write boldly. Prove everything.";
    return () => {
      window.scrollTo(0, 0);
    };
  }, []);

  return (
    <div className="relative min-h-screen overflow-x-hidden bg-[var(--c-bg)] text-[var(--c-ink)]">
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(structuredData) }} />

      <Nav />

      <main>
        <Hero />
        <Manifesto />
        <IndexRail />
        <Features />
        <Process />
        <Telemetry />
        <Testimonials />
        <Pricing />
        <CTA />
      </main>

      <Footer />
    </div>
  );
}
