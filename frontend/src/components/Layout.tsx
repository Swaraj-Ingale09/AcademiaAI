import { useState, type ReactNode } from "react";
import { useLocation } from "react-router-dom";
import { motion, AnimatePresence } from "framer-motion";
import Sidebar from "./Sidebar";
import TopBar from "./TopBar";

const pageTitles: Record<string, { title: string; subtitle: string }> = {
  "/dashboard":    { title: "Dashboard",           subtitle: "Your scholarly command center." },
  "/plagiarism":   { title: "Plagiarism Check",    subtitle: "Scan content against billions of sources." },
  "/ai-detection": { title: "AI Detector",         subtitle: "Detect AI-generated content with ML analysis." },
  "/paraphraser":  { title: "Paraphraser",         subtitle: "Rewrite text with 9 AI-powered modes." },
  "/grammar":      { title: "Grammar Checker",     subtitle: "Fix grammar, spelling, and style issues." },
  "/humanizer":    { title: "AI Humanizer",        subtitle: "Make AI text sound naturally human-written." },
  "/format-check": { title: "Format Verifier",     subtitle: "Check compliance with 9 academic standards." },
  "/citations":    { title: "Citation Manager",    subtitle: "Generate and manage academic citations." },
  "/research":     { title: "Research Search",     subtitle: "Search 200M+ academic papers instantly." },
  "/writing":      { title: "Writing Analysis",    subtitle: "Readability, grade level, and quality metrics." },
  "/compare":      { title: "Document Compare",    subtitle: "Compare two texts for similarity." },
  "/scan-history": { title: "Scan History",        subtitle: "View your previous scan results." },
};

/**
 * The study shell: a near-black room with a registration grid,
 * two soft light fields (scan blue + phosphor), and the content
 * sheet floating in the middle of it.
 */
export default function Layout({ children }: { children: ReactNode }) {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const location = useLocation();
  const info = pageTitles[location.pathname] || { title: "AcademiaAI", subtitle: "" };

  return (
    <div className="min-h-screen bg-[#FBF7EF] dark:bg-[#0C0B0A] relative">
      {/* registration grid — the proofing table */}
      <div
        className="pointer-events-none fixed inset-0 opacity-[0.4] dark:opacity-[0.35]"
        style={{
          backgroundImage:
            "linear-gradient(rgba(23,20,15,0.05) 1px, transparent 1px), linear-gradient(90deg, rgba(23,20,15,0.05) 1px, transparent 1px)",
          backgroundSize: "72px 72px",
        }}
        aria-hidden="true"
      />
      {/* the daylight: two soft light fields */}
      <div className="pointer-events-none fixed -right-32 top-16 h-96 w-96 rounded-full bg-[#C9A96A]/10 blur-[100px] drift-slow" aria-hidden="true" />
      <div className="pointer-events-none fixed left-[18%] bottom-0 h-72 w-72 rounded-full bg-[#8FCDBA]/5 blur-[100px] drift" aria-hidden="true" />

      <Sidebar collapsed={collapsed} onToggle={() => setCollapsed(!collapsed)} mobileOpen={mobileOpen} onMobileClose={() => setMobileOpen(false)} />
      <div className={`flex flex-col min-h-screen transition-[margin] duration-300 ease-[cubic-bezier(0.2,0.8,0.2,1)] ${collapsed ? "lg:ml-[72px]" : "lg:ml-64"}`}>
        <TopBar title={info.title} subtitle={info.subtitle} onMenuClick={() => setMobileOpen(true)} />
        <main className="flex-1 p-4 sm:p-5 lg:p-8 relative">
          <AnimatePresence mode="wait">
            <motion.div
              key={location.pathname}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.22, ease: [0.2, 0.8, 0.2, 1] }}
              className="mx-auto w-full max-w-[1360px]"
            >
              {children}
            </motion.div>
          </AnimatePresence>
        </main>
      </div>
    </div>
  );
}
