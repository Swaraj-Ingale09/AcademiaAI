import { useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { motion, AnimatePresence } from "framer-motion";
import { useAuthStore } from "@/stores/authStore";
import { cn } from "@/utils";
import {
  LayoutDashboard,
  Shield,
  Brain,
  PenTool,
  SpellCheck,
  Sparkles,
  FileCheck,
  BookOpen,
  Search,
  BarChart3,
  GitCompare,
  History,
  ChevronLeft,
  ChevronRight,
  LogOut,
} from "lucide-react";

/* ─── Nav Structure ─── */
const navGroups = [
  {
    label: "Overview",
    items: [
      { path: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
    ],
  },
  {
    label: "Integrity",
    items: [
      { path: "/plagiarism",    label: "Plagiarism Check", icon: Shield },
      { path: "/scan-history",  label: "Scan History",     icon: History },
      { path: "/ai-detection",  label: "AI Detector",      icon: Brain },
      { path: "/compare",       label: "Compare Docs",     icon: GitCompare },
    ],
  },
  {
    label: "Writing",
    items: [
      { path: "/writing",       label: "Writing Analysis", icon: BarChart3 },
      { path: "/paraphraser",   label: "Paraphraser",      icon: PenTool },
      { path: "/grammar",       label: "Grammar Checker",  icon: SpellCheck },
      { path: "/humanizer",     label: "AI Humanizer",     icon: Sparkles },
    ],
  },
  {
    label: "Academic",
    items: [
      { path: "/format-check",  label: "Format Verifier",  icon: FileCheck },
      { path: "/citations",     label: "Citations",        icon: BookOpen },
      { path: "/research",      label: "Research Search",  icon: Search },
    ],
  },
];

/* The mark: a sheet of paper crossed by a reading beam */
function BeamMark({ size = 16 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <rect x="5" y="3" width="14" height="18" rx="1.5" stroke="currentColor" strokeWidth="1.8" />
      <path d="M8 8h8M8 11.5h8M8 15h5" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" opacity="0.55" />
      <path d="M2.5 12h19" stroke="#8FCDBA" strokeWidth="1.8" strokeLinecap="round" />
    </svg>
  );
}

/* ─── Sidebar ─── */
export default function Sidebar({
  collapsed,
  onToggle,
  mobileOpen,
  onMobileClose,
}: {
  collapsed: boolean;
  onToggle: () => void;
  mobileOpen?: boolean;
  onMobileClose?: () => void;
}) {
  const location = useLocation();
  const { user, logout } = useAuthStore();
  const [hovered, setHovered] = useState<string | null>(null);

  const sidebarWidth = collapsed ? 72 : 256;

  const SidebarContent = () => (
    <div className="flex h-full flex-col">

      {/* ── Logo ── */}
      <div className={cn(
        "flex h-14 flex-shrink-0 items-center border-b border-[#2B2723]",
        collapsed ? "justify-center px-0" : "px-4 gap-2.5"
      )}>
        <Link
          to="/dashboard"
          className="flex items-center gap-2.5 overflow-hidden"
          onClick={onMobileClose}
        >
          <div className="flex h-8 w-8 flex-shrink-0 items-center justify-center rounded-lg border border-[#302C27] bg-[#171613] text-[#F0EADE] shadow-[0_0_20px_rgba(201,169,106,0.18)]">
            <BeamMark size={15} />
          </div>
          <AnimatePresence>
            {!collapsed && (
              <motion.div
                initial={{ opacity: 0, width: 0 }}
                animate={{ opacity: 1, width: "auto" }}
                exit={{ opacity: 0, width: 0 }}
                transition={{ duration: 0.15 }}
                className="overflow-hidden"
              >
                <span className="whitespace-nowrap font-display text-[17px] tracking-tight text-[#F0EADE]">
                  Academia<span className="italic text-[#C9A96A]">AI</span>
                </span>
              </motion.div>
            )}
          </AnimatePresence>
        </Link>
      </div>

      {/* ── Navigation ── */}
      <nav className="flex-1 overflow-y-auto overflow-x-hidden py-3 px-2 space-y-0.5">
        {navGroups.map((group) => (
          <div key={group.label} className={cn("mb-1", !collapsed && "mb-3")}>

            {/* Group Label */}
            <AnimatePresence>
              {!collapsed && (
                <motion.div
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  exit={{ opacity: 0 }}
                  transition={{ duration: 0.1 }}
                  className="nav-section-label mb-1"
                >
                  {group.label}
                </motion.div>
              )}
            </AnimatePresence>

            {/* Items */}
            {group.items.map((item) => {
              const isActive = location.pathname === item.path;
              const Icon = item.icon;
              return (
                <div key={item.path} className="relative">
                  <Link
                    to={item.path}
                    onClick={onMobileClose}
                    onMouseEnter={() => setHovered(item.path)}
                    onMouseLeave={() => setHovered(null)}
                    className={cn(
                      isActive ? "nav-item-active" : "nav-item",
                      "w-full",
                      collapsed && "justify-center px-0"
                    )}
                  >
                    <Icon
                      className={cn(
                        "h-[18px] w-[18px] flex-shrink-0",
                        collapsed && "mx-auto"
                      )}
                      strokeWidth={isActive ? 2.5 : 2}
                    />
                    <AnimatePresence>
                      {!collapsed && (
                        <motion.span
                          initial={{ opacity: 0, width: 0 }}
                          animate={{ opacity: 1, width: "auto" }}
                          exit={{ opacity: 0, width: 0 }}
                          transition={{ duration: 0.15 }}
                          className="overflow-hidden whitespace-nowrap"
                        >
                          {item.label}
                        </motion.span>
                      )}
                    </AnimatePresence>
                  </Link>

                  {/* Collapsed Tooltip */}
                  <AnimatePresence>
                    {collapsed && hovered === item.path && (
                      <motion.div
                        initial={{ opacity: 0, x: -6 }}
                        animate={{ opacity: 1, x: 0 }}
                        exit={{ opacity: 0, x: -4 }}
                        transition={{ duration: 0.12 }}
                        className="tooltip top-1/2 -translate-y-1/2 z-50 pointer-events-none"
                      >
                        {item.label}
                        <div className="absolute left-0 top-1/2 -translate-x-[3px] -translate-y-1/2 w-1.5 h-1.5 rotate-45 bg-[#17140F] dark:bg-[#26231F]" />
                      </motion.div>
                    )}
                  </AnimatePresence>
                </div>
              );
            })}
          </div>
        ))}
      </nav>

      {/* ── Collapse Toggle ── */}
      <div className="flex-shrink-0 px-2 py-1">
        <button
          onClick={onToggle}
          className={cn(
            "nav-item w-full",
            collapsed && "justify-center px-0"
          )}
          aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
        >
          {collapsed ? (
            <ChevronRight className="h-4 w-4 mx-auto" />
          ) : (
            <>
              <ChevronLeft className="h-4 w-4 flex-shrink-0" />
              <span>Collapse</span>
            </>
          )}
        </button>
      </div>

      {/* ── User Footer ── */}
      <div className="flex-shrink-0 border-t border-[#2B2723] px-2 py-2.5">
        <div className={cn(
          "flex items-center gap-2.5 px-2.5 py-2 rounded-xl",
          "hover:bg-[#171613] transition-colors duration-150",
          collapsed && "justify-center"
        )}>
          {/* Avatar */}
          <div className="relative flex-shrink-0">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#1D1B18] text-[#C9A96A] text-sm font-bold border border-[#302C27]">
              {(user?.username || user?.email || "U")[0].toUpperCase()}
            </div>
            <span className="absolute -bottom-0.5 -right-0.5 flex h-2.5 w-2.5">
              <span className="absolute inline-flex h-full w-full rounded-full bg-[#7FB08C] opacity-75 animate-ping-slow" />
              <span className="relative inline-flex h-2.5 w-2.5 rounded-full bg-[#7FB08C] border-2 border-[#0C0B0A]" />
            </span>
          </div>

          <AnimatePresence>
            {!collapsed && (
              <motion.div
                initial={{ opacity: 0, width: 0 }}
                animate={{ opacity: 1, width: "auto" }}
                exit={{ opacity: 0, width: 0 }}
                transition={{ duration: 0.15 }}
                className="min-w-0 flex-1 overflow-hidden"
              >
                <p className="truncate text-[13px] font-semibold text-[#F0EADE]">
                  {user?.username || user?.email?.split("@")[0]}
                </p>
                <p className="truncate font-mono text-[10px] uppercase tracking-[0.14em] text-[#857E72]">
                  {user?.role ? user.role.charAt(0).toUpperCase() + user.role.slice(1) : "User"}
                </p>
              </motion.div>
            )}
          </AnimatePresence>

          <AnimatePresence>
            {!collapsed && (
              <motion.button
                initial={{ opacity: 0, scale: 0.8 }}
                animate={{ opacity: 1, scale: 1 }}
                exit={{ opacity: 0, scale: 0.8 }}
                onClick={() => {
                  logout();
                  window.location.href = "/login";
                }}
                className="flex-shrink-0 rounded-lg p-1.5 text-[#857E72] transition-all duration-150 hover:bg-[#E08A66]/10 hover:text-[#E08A66]"
                title="Sign out"
                aria-label="Sign out"
              >
                <LogOut className="h-3.5 w-3.5" />
              </motion.button>
            )}
          </AnimatePresence>
        </div>
      </div>
    </div>
  );

  return (
    <>
      {/* ── Desktop Sidebar ── */}
      <motion.aside
        animate={{ width: sidebarWidth }}
        transition={{ duration: 0.2, ease: [0.19, 1, 0.22, 1] }}
        className={cn(
          "fixed left-0 top-0 h-screen z-40",
          "hidden lg:flex flex-col",
          "bg-[#0E0D0B]",
          "border-r border-[#2B2723]",
          "overflow-hidden"
        )}
      >
        <SidebarContent />
      </motion.aside>

      {/* ── Mobile Drawer ── */}
      <AnimatePresence>
        {mobileOpen && (
          <>
            {/* Backdrop */}
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.2 }}
              className="fixed inset-0 z-40 bg-black/60 backdrop-blur-sm lg:hidden"
              onClick={onMobileClose}
            />

            {/* Drawer */}
            <motion.aside
              initial={{ x: -280 }}
              animate={{ x: 0 }}
              exit={{ x: -280 }}
              transition={{ duration: 0.25, ease: [0.19, 1, 0.22, 1] }}
              style={{ width: 256 }}
              className={cn(
                "fixed left-0 top-0 h-screen z-50 flex flex-col",
                "bg-[#0E0D0B]",
                "border-r border-[#2B2723]",
                "lg:hidden"
              )}
            >
              <SidebarContent />
            </motion.aside>
          </>
        )}
      </AnimatePresence>
    </>
  );
}
