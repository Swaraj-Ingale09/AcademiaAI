import { useState, type ReactNode } from "react";
import { useLocation } from "react-router-dom";
import Sidebar from "./Sidebar";
import TopBar from "./TopBar";
import { useAuthStore } from "@/stores/authStore";

const pageTitles: Record<string, { title: string; subtitle: string }> = {
  "/plagiarism":   { title: "Plagiarism Check",    subtitle: "Scan content against millions of sources." },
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

export default function Layout({ children }: { children: ReactNode }) {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const location = useLocation();
  const isAdmin = useAuthStore((s) => s.user?.is_admin) ?? false;

  // The dashboard's subtitle depends on which dashboard the role renders:
  // personal workspace for regular users, system monitoring for admins.
  const info =
    location.pathname === "/dashboard"
      ? {
          title: "Dashboard",
          subtitle: isAdmin
            ? "System health & performance overview."
            : "Your workspace — activities, quota and results.",
        }
      : pageTitles[location.pathname] || { title: "AcademiaAI", subtitle: "" };

  return (
    <div className="min-h-screen surface-base">
      <Sidebar
        collapsed={collapsed}
        onToggle={() => setCollapsed(!collapsed)}
        mobileOpen={mobileOpen}
        onMobileClose={() => setMobileOpen(false)}
      />

      {/* Main content area — responsive offset: 256px / 64px on desktop, 0 on mobile */}
      <div
        className={`flex flex-col min-h-screen transition-[margin] duration-300 ease-[cubic-bezier(0.2,0.8,0.2,1)] ${
          collapsed ? "lg:ml-16" : "lg:ml-64"
        }`}
      >
        <TopBar
          title={info.title}
          subtitle={info.subtitle}
          onMenuClick={() => setMobileOpen(true)}
        />

        <main className="flex-1 p-4 sm:p-5 lg:p-8">
          <div className="mx-auto w-full max-w-[1360px]">
            {children}
          </div>
        </main>
      </div>
    </div>
  );
}
