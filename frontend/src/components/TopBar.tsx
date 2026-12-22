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
        "border-b border-surface-200/80 dark:border-[#2B2723]",
        "bg-[#FBF7EF]/90 dark:bg-[#0C0B0A]/90",
        "backdrop-blur-xl px-5 lg:px-6",
        "gap-4"
      )}
    >
      {/* the reading light — a scan-blue → phosphor hairline */}
      <div
        className="absolute inset-x-0 bottom-0 h-px bg-gradient-to-r from-[#C9A96A]/70 via-[#8FCDBA]/45 to-[#C9A96A]/70"
        aria-hidden="true"
      />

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
          <h1 className="truncate font-display text-[19px] leading-tight tracking-tight text-surface-900 dark:text-[#F0EADE]">
            {title}
          </h1>
          {subtitle && (
            <p className="hidden truncate font-mono text-[10px] uppercase tracking-[0.14em] leading-tight text-surface-400 dark:text-surface-500 sm:block">
              {subtitle}
            </p>
          )}
        </div>
      </div>

      {/* Right — Actions */}
      <div className="flex flex-shrink-0 items-center gap-2">
        {/* Theme toggle */}
        <motion.button
          whileTap={{ scale: 0.92 }}
          onClick={toggleTheme}
          className={cn(
            "flex h-8 w-8 items-center justify-center rounded-lg",
            "border border-surface-200 dark:border-[#302C27]",
            "bg-white dark:bg-[#171613]",
            "text-surface-500 dark:text-surface-400",
            "hover:text-surface-900 dark:hover:text-[#F0EADE]",
            "hover:bg-surface-100 dark:hover:bg-[#22201C]",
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
        <div className="mx-1 hidden h-5 w-px bg-surface-200 dark:bg-[#302C27] sm:block" />

        {/* User chip */}
        <div className={cn(
          "hidden sm:flex items-center gap-2.5",
          "pl-2.5 pr-3 py-1.5 rounded-xl",
          "bg-surface-100 dark:bg-[#171613]",
          "border border-surface-200 dark:border-[#302C27]"
        )}>
          <div className="flex h-6 w-6 flex-shrink-0 items-center justify-center rounded-md bg-accent-50 dark:bg-accent-500/20 text-accent-700 dark:text-accent-300 text-[11px] font-bold">
            {(user?.username || user?.email || "U")[0].toUpperCase()}
          </div>
          <span className="max-w-[120px] truncate text-[13px] font-medium text-surface-700 dark:text-surface-300">
            {user?.username || user?.email?.split("@")[0] || "User"}
          </span>
        </div>
      </div>
    </header>
  );
}
