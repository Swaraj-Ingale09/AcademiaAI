import { forwardRef, type InputHTMLAttributes, type TextareaHTMLAttributes, useId } from "react";
import { cn } from "@/utils";

interface FieldProps extends InputHTMLAttributes<HTMLInputElement> {
  label?: string;
  hint?: string;
}

/**
 * DESIGN.md `field` — 48px input on the surface tone, label above,
 * hint below. Focus ring is global (design/base.css).
 */
const Field = forwardRef<HTMLInputElement, FieldProps>(
  ({ label, hint, className, id, ...props }, ref) => {
    const autoId = useId();
    const fieldId = id ?? autoId;
    return (
      <div className="flex flex-col gap-xs">
        {label && (
          <label htmlFor={fieldId} className="text-label text-muted">
            {label}
          </label>
        )}
        <input
          ref={ref}
          id={fieldId}
          className={cn(
            "h-12 w-full rounded-md border border-hairline bg-surface px-md text-body text-ink",
            "placeholder:text-muted transition-colors duration-quick ease-ease",
            "hover:border-muted focus:border-ink",
            className
          )}
          {...props}
        />
        {hint && <p className="text-body-sm text-muted">{hint}</p>}
      </div>
    );
  }
);
Field.displayName = "Field";

export default Field;

interface TextAreaFieldProps extends TextareaHTMLAttributes<HTMLTextAreaElement> {
  label?: string;
  hint?: string;
}

/** The same field, as a textarea (drafts and paraphrase inputs). */
export const TextAreaField = forwardRef<HTMLTextAreaElement, TextAreaFieldProps>(
  ({ label, hint, className, id, ...props }, ref) => {
    const autoId = useId();
    const fieldId = id ?? autoId;
    return (
      <div className="flex flex-col gap-xs">
        {label && (
          <label htmlFor={fieldId} className="text-label text-muted">
            {label}
          </label>
        )}
        <textarea
          ref={ref}
          id={fieldId}
          className={cn(
            "w-full rounded-md border border-hairline bg-surface px-md py-sm text-body text-ink",
            "placeholder:text-muted transition-colors duration-quick ease-ease",
            "hover:border-muted focus:border-ink",
            className
          )}
          {...props}
        />
        {hint && <p className="text-body-sm text-muted">{hint}</p>}
      </div>
    );
  }
);
TextAreaField.displayName = "TextAreaField";
