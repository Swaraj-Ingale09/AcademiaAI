import { forwardRef, type ButtonHTMLAttributes } from "react";
import { cn } from "@/utils";

type Variant = "primary" | "secondary" | "on-light";

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  /**
   * primary   — the lime pill: the one main action (ink pill in light theme)
   * secondary — quiet outline pill for secondary actions
   * on-light  — ink pill for use on the paper sheet
   */
  variant?: Variant;
}

const variants: Record<Variant, string> = {
  primary:
    "bg-action text-action-fg hover:bg-action-pressed active:translate-y-px",
  secondary:
    "border border-hairline bg-transparent text-ink hover:bg-surface",
  "on-light":
    "bg-ink text-canvas hover:opacity-85",
};

/**
 * DESIGN.md `button-primary` / `button-secondary` / `button-on-light`.
 * 44px pill, label type, 150 ms colour transitions. Focus ring comes
 * from the global :focus-visible rule in design/base.css.
 */
const Button = forwardRef<HTMLButtonElement, ButtonProps>(
  ({ variant = "primary", className, type = "button", ...props }, ref) => (
    <button
      ref={ref}
      type={type}
      className={cn(
        "inline-flex h-11 items-center justify-center gap-2 rounded-pill p-action text-label font-medium",
        "transition-colors duration-quick ease-ease",
        "disabled:pointer-events-none disabled:opacity-40",
        variants[variant],
        className
      )}
      {...props}
    />
  )
);
Button.displayName = "Button";

export default Button;
