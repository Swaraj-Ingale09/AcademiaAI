import { useThemeStore } from "@/stores/themeStore";
import { useAuthStore } from "@/stores/authStore";
import { Sun, Moon, Menu } from "lucide-react";
import { motion } from "framer-motion";
import { cn } from "@/utils";

interface TopBarProps {
  title: string;
  subtitle: string;
  onMenuClick?: () => void;
}

export default function TopBar({ title, subtitle, onMenuClick }: TopBarProps) {
  const { theme, toggleTheme } = useThemeStore();
  const { user } = useAuthStore();

  return (
    <header
      className={cn(
        "sticky top-0 z-30 h-14 flex items-center justify-between",
        "border-b border-surface-200/80 dark:border-white/[0.06]",
        "bg-surface-50/90 dark:bg-[#0b0e18]/90",
        "backdrop-blur-xl px-5 lg:px-6",
        "gap-4"
      )}
    >
      {/* Azure→gold hairline under the header */}
      <div className="absolute inset-x-0 bottom-0 h-px bg-gradient-to-r from-brand-500/50 via-brand-400/20 to-[#f2b33d]/50" aria-hidden="true" />
      {/* Left — Mobile menu + Title */}
      <div className="flex items-center gap-3 min-w-0">
        {/* Mobile hamburger */}
        <button
          onClick={onMenuClick}
          className="lg:hidden flex-shrink-0 btn-icon btn-ghost"
          aria-label="Open menu"
        >
          <Menu className="h-4 w-4" />
        </button>

        {/* Title area */}
        <div className="min-w-0">
          <h1 className="text-[15px] font-semibold tracking-tight text-surface-900 dark:text-white truncate leading-tight">
            {title}
          </h1>
          {subtitle && (
            <p className="font-mono text-[10px] tracking-wide text-surface-400 dark:text-surface-500 truncate leading-tight hidden sm:block">
              {subtitle}
            </p>
          )}
        </div>
      </div>

      {/* Right — Actions */}
      <div className="flex items-center gap-2 flex-shrink-0">

        {/* Theme toggle */}
        <motion.button
          whileTap={{ scale: 0.92 }}
          onClick={toggleTheme}
          className={cn(
            "flex h-8 w-8 items-center justify-center rounded-lg",
            "border border-surface-200 dark:border-surface-700/60",
            "bg-white dark:bg-surface-800/60",
            "text-surface-500 dark:text-surface-400",
            "hover:text-surface-900 dark:hover:text-white",
            "hover:bg-surface-100 dark:hover:bg-surface-700/60",
            "transition-all duration-150"
          )}
          title={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}
          aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}
        >
          <motion.div
            key={theme}
            initial={{ rotate: -90, opacity: 0, scale: 0.8 }}
            animate={{ rotate: 0,  opacity: 1, scale: 1 }}
            transition={{ duration: 0.2 }}
          >
            {theme === "dark"
              ? <Sun  className="h-4 w-4" />
              : <Moon className="h-4 w-4" />
            }
          </motion.div>
        </motion.button>

        {/* Divider */}
        <div className="hidden sm:block w-px h-5 bg-surface-200 dark:bg-surface-700/60 mx-1" />

        {/* User chip */}
        <div className={cn(
          "hidden sm:flex items-center gap-2.5",
          "pl-2.5 pr-3 py-1.5 rounded-xl",
          "bg-surface-100 dark:bg-surface-800/60",
          "border border-surface-200 dark:border-surface-700/60"
        )}>
          <div className="flex h-6 w-6 items-center justify-center rounded-lg bg-brand-100 dark:bg-brand-500/20 text-brand-700 dark:text-brand-300 text-[11px] font-bold flex-shrink-0">
            {(user?.username || user?.email || "U")[0].toUpperCase()}
          </div>
          <span className="text-[13px] font-medium text-surface-700 dark:text-surface-300 max-w-[120px] truncate">
            {user?.username || user?.email?.split("@")[0] || "User"}
          </span>
        </div>
      </div>
    </header>
  );
}
