import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

/**
 * Number formatting helpers.
 *
 * Every helper below accepts `unknown` on purpose. API payloads are not
 * guaranteed to carry every field (cold database, older backend, partial
 * response), and calling `.toFixed()` / `.toLocaleString()` directly on a
 * missing value throws and takes the whole page down via the ErrorBoundary.
 * Route display values through these instead.
 */

function isNum(v: unknown): v is number {
  return typeof v === "number" && Number.isFinite(v);
}

export function formatNumber(num: unknown, fallback = "—"): string {
  return isNum(num) ? new Intl.NumberFormat().format(num) : fallback;
}

export function formatPercentage(value: unknown, decimals = 1, fallback = "—"): string {
  return isNum(value) ? `${value.toFixed(decimals)}%` : fallback;
}

/** Fixed-decimal string without a `%` suffix (e.g. `0.842`). */
export function formatDecimal(value: unknown, decimals = 1, fallback = "—"): string {
  return isNum(value) ? value.toFixed(decimals) : fallback;
}

export function getScoreColor(score: number): string {
  if (!isNum(score)) return "#a39d92";
  if (score < 20) return "#22c55e";
  if (score < 40) return "#84cc16";
  if (score < 60) return "#eab308";
  if (score < 80) return "#f97316";
  return "#8e4a4a";
}

export function getScoreLabel(score: number): string {
  if (!isNum(score)) return "Unavailable";
  if (score < 20) return "Excellent";
  if (score < 40) return "Good";
  if (score < 60) return "Moderate";
  if (score < 80) return "Concerning";
  return "Critical";
}

export function truncateText(text: string, maxLength: number): string {
  if (text.length <= maxLength) return text;
  return text.slice(0, maxLength).trim() + "...";
}

export function copyToClipboard(text: string): Promise<void> {
  return navigator.clipboard.writeText(text);
}
