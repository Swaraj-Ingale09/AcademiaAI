import { cn } from "@/utils";

interface ScanLineProps {
  className?: string;
}

/**
 * DESIGN.md motion: "a scan line while working". A 1px line that sweeps
 * its container while a check is in flight — lime on dark, ink on paper
 * (never lime text/graphic on light). No glow (DESIGN.md L70). Reduced
 * motion gets a static line (the global CSS floor kills the animation).
 */
export default function ScanLine({ className }: ScanLineProps) {
  return (
    <div
      className={cn("pointer-events-none absolute inset-0 overflow-hidden", className)}
      aria-hidden="true"
    >
      <div className="absolute inset-x-0 top-0 h-px animate-scan bg-[var(--proof-text)]" />
    </div>
  );
}
