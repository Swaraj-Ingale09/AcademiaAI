import { type ReactNode } from "react";
import { cn } from "@/utils";

interface GradientIconProps {
  children: ReactNode;
  gradient?: string;
  size?: "sm" | "md" | "lg" | "xl";
  className?: string;
}

const sizes = {
  sm: "w-10 h-10 rounded-xl",
  md: "w-12 h-12 rounded-2xl",
  lg: "w-14 h-14 rounded-2xl",
  xl: "w-16 h-16 rounded-3xl",
};

const iconSizes = {
  sm: "w-5 h-5",
  md: "w-6 h-6",
  lg: "w-7 h-7",
  xl: "w-8 h-8",
};

const gradients: Record<string, string> = {
  indigo: "from-brand-400 to-brand-600",
  purple: "from-brand-500 to-accent-400",
  pink: "from-accent-400 to-accent-600",
  emerald: "from-accent-400 to-accent-600",
  amber: "from-amber-500 to-orange-500",
  cyan: "from-brand-400 to-brand-500",
  red: "from-red-500 to-rose-500",
  blue: "from-brand-400 to-brand-600",
};

export default function GradientIcon({
  children,
  gradient = "indigo",
  size = "md",
  className,
}: GradientIconProps) {
  return (
    <div
      className={cn(
        "flex items-center justify-center bg-gradient-to-br shadow-lg",
        sizes[size],
        gradients[gradient] || gradient,
        className
      )}
    >
      <div className={iconSizes[size]}>{children}</div>
    </div>
  );
}
