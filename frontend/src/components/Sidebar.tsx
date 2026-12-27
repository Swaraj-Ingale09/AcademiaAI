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
  Zap,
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

/* ─── Sidebar ─── */

/**
 * The sidebar body.
 *
 * IMPORTANT: this must stay a module-level component. It used to be declared
 * inline inside `Sidebar` as `const SidebarContent = () => (...)`, which gave
 * React a brand-new component type on every render. Any state change (hover
 * enter/leave, tooltip, route change) then unmounted and remounted the whole
 * subtree, replaying every entrance animation and visibly "flashing" the nav.
 */
function SidebarContent({
  collapsed,
  onToggle,
  onMobileClose,
  user,
  logout,
  location,
}: {
  collapsed: boolean;
  onToggle: () => void;
  onMobileClose?: () => void;
  user: { username?: string; email?: string; role?: string; is_admin?: boolean } | null;
  logout: () => void;
  location: { pathname: string };
}) {
  const [hovered, setHovered] = useState<string | null>(null);

  return (
    <div className="flex h-full flex-col">

      {/* ── Logo ── */}
      <div className={cn(
        "flex h-14 flex-shrink-0 items-center border-b",
        "border-surface-200/80 dark:border-white/[0.06]",
        collapsed ? "justify-center px-0" : "px-4 gap-2.5"
      )}>
        <Link
          to="/"
          className="flex items-center gap-2.5 overflow-hidden"
          onClick={onMobileClose}
        >
          <div className="flex h-8 w-8 flex-shrink-0 items-center justify-center rounded-xl bg-brand-600 shadow-glow-brand-sm">
            <Zap className="h-4 w-4 text-white" strokeWidth={2.5} />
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
                <span className="whitespace-nowrap text-[15px] font-bold text-surface-900 dark:text-white tracking-tight">
                  Academia<span className="text-brand-500">AI</span>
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
              // Master admins see the console label on the dashboard entry
              const label =
                item.path === "/dashboard" && user?.is_admin ? "Admin Console" : item.label;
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
                          {label}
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
                        {label}
                        <div className="absolute left-0 top-1/2 -translate-x-[3px] -translate-y-1/2 w-1.5 h-1.5 rotate-45 bg-surface-900 dark:bg-surface-700" />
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
      <div className={cn(
        "flex-shrink-0 border-t border-surface-200/80 dark:border-white/[0.06]",
        "px-2 py-2.5"
      )}>
        <div className={cn(
          "flex items-center gap-2.5 px-2.5 py-2 rounded-xl",
          "hover:bg-surface-100 dark:hover:bg-surface-800/40 transition-colors duration-150",
          collapsed && "justify-center"
        )}>
          {/* Avatar */}
          <div className="relative flex-shrink-0">
            <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-brand-100 dark:bg-brand-500/20 text-brand-700 dark:text-brand-300 text-sm font-bold">
              {(user?.username || user?.email || "U")[0].toUpperCase()}
            </div>
            <span className="absolute -bottom-0.5 -right-0.5 flex h-2.5 w-2.5">
              <span className="absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75 animate-ping-slow" />
              <span className="relative inline-flex h-2.5 w-2.5 rounded-full bg-emerald-500 border-2 border-white dark:border-[#121629]" />
            </span>
          </div>

          <AnimatePresence>
            {!collapsed && (
              <motion.div
                initial={{ opacity: 0, width: 0 }}
                animate={{ opacity: 1, width: "auto" }}
                exit={{ opacity: 0, width: 0 }}
                className="min-w-0 flex-1 overflow-hidden"
              >
                <p className="truncate text-[13px] font-semibold text-surface-900 dark:text-white">
                  {user?.username || user?.email?.split("@")[0]}
                </p>
                <p className="truncate text-[11px] text-surface-400 dark:text-surface-500">
                  {user?.is_admin
                    ? "Master Admin"
                    : user?.role
                      ? user.role.charAt(0).toUpperCase() + user.role.slice(1)
                      : "User"}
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
                className="flex-shrink-0 rounded-lg p-1.5 text-surface-400 transition duration-150 hover:bg-red-50 hover:text-red-500 dark:hover:bg-red-500/10 dark:text-surface-500"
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
}

/* ─── Shell (desktop rail + mobile drawer) ─── */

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

  const sidebarWidth = collapsed ? 64 : 256;
  const contentProps = {
    collapsed,
    onToggle,
    onMobileClose,
    user,
    logout,
    location,
  };

  return (
    <>
      {/* ── Desktop Sidebar ── */}
      <motion.aside
        animate={{ width: sidebarWidth }}
        transition={{ duration: 0.2, ease: [0.19, 1, 0.22, 1] }}
        className={cn(
          "fixed left-0 top-0 h-screen z-40",
          "hidden lg:flex flex-col",
          "bg-white dark:bg-[#121629]",
          "border-r border-surface-200/80 dark:border-white/[0.06]",
          "overflow-hidden"
        )}
      >
        <SidebarContent {...contentProps} />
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
              className="fixed inset-0 z-40 bg-black/50 lg:hidden"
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
                "bg-white dark:bg-[#121629]",
                "border-r border-surface-200/80 dark:border-white/[0.06]",
                "lg:hidden"
              )}
            >
              <SidebarContent {...contentProps} />
            </motion.aside>
          </>
        )}
      </AnimatePresence>
    </>
  );
}
