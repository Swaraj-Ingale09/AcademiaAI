import { useEffect } from "react";
import Nav from "@/components/landing/Nav";
import Hero from "@/components/landing/Hero";
import Sweep from "@/components/landing/Sweep";
import Journey from "@/components/landing/Journey";
import Instruments from "@/components/landing/Instruments";
import Footer from "@/components/landing/Footer";
import { useCinema } from "@/hooks/useCinema";

const structuredData = {
  "@context": "https://schema.org",
  "@type": "SoftwareApplication",
  name: "AcademiaAI",
  applicationCategory: "EducationalApplication",
  operatingSystem: "Web",
  description:
    "AI-powered academic integrity platform for plagiarism detection, AI content detection, grammar checking, paraphrasing, format verification, and citation management.",
  url: "https://academiaai.com",
};

/**
 * Landing — Ultraviolet.
 *
 *   Chamber hero: a sheet suspended in the void, the light reads the headline
 *   → the sweep: scroll drives a beam down a pinned document
 *   → the six-light journey: one sheet from retrieve to sealed proof
 *   → the instruments index
 *   → the closing footer.
 */
export default function Landing() {
  useCinema();

  useEffect(() => {
    document.title = "AcademiaAI — Write boldly. Prove everything.";
    return () => { window.scrollTo(0, 0); };
  }, []);

  return (
    <div className="p-stage relative min-h-screen overflow-x-clip film-grain">
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(structuredData) }} />
      <Nav />
      <main id="main-content">
        <Hero />
        <Sweep />
        <Journey />
        <Instruments />
      </main>
      <Footer />
    </div>
  );
}
