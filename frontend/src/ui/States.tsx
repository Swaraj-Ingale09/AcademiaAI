import { type ReactNode } from "react";
import { FileText, TriangleAlert, Loader2, RotateCw } from "lucide-react";
import { cn } from "@/utils";
import Button from "./Button";

interface StateProps {
  title: string;
  description?: string;
  icon?: ReactNode;
  action?: { label: string; onClick: () => void };
}

function StateCard({ title, description, icon, action, role, tone }: StateProps & { role: "status" | "alert"; tone: "muted" | "flag" }) {
  return (
    <div
      role={role}
      className={cn(
        "flex flex-col items-center gap-sm rounded-lg border border-hairline bg-surface p-xl text-center"
      )}
    >
      <span
        className={cn(
          "flex h-11 w-11 items-center justify-center rounded-md bg-raised",
          tone === "flag" ? "text-flag" : "text-muted"
        )}
        aria-hidden="true"
      >
        {icon}
      </span>
      <p className="font-display text-title text-ink">{title}</p>
      {description && (
        <p className="max-w-measure text-body-sm leading-relaxed text-muted">{description}</p>
      )}
      {action && (
        <Button variant="secondary" onClick={action.onClick} className="mt-xs">
          <RotateCw className="h-3.5 w-3.5" aria-hidden="true" />
          {action.label}
        </Button>
      )}
    </div>
  );
}

export function EmptyState({ title, description, icon }: StateProps) {
  return (
    <StateCard
      role="status"
      tone="muted"
      title={title}
      description={description}
      icon={icon ?? <FileText className="h-5 w-5" aria-hidden="true" />}
    />
  );
}

export function ErrorState({ title, description, action, icon }: StateProps) {
  return (
    <StateCard
      role="alert"
      tone="flag"
      title={title}
      description={description}
      action={action}
      icon={icon ?? <TriangleAlert className="h-5 w-5" aria-hidden="true" />}
    />
  );
}

export function LoadingState({ title, description }: { title: string; description?: string }) {
  return (
    <div
      role="status"
      aria-live="polite"
      className="space-y-md rounded-lg border border-hairline bg-surface p-xl"
    >
      <div className="flex items-center gap-sm">
        <Loader2 className="h-5 w-5 animate-spin text-muted" aria-hidden="true" />
        <p className="font-display text-title text-ink">{title}</p>
      </div>
      {description && <p className="text-body-sm text-muted">{description}</p>}
      <div className="space-y-xs" aria-hidden="true">
        <div className="h-3 w-3/4 animate-pulse rounded-sm bg-hairline" />
        <div className="h-3 w-2/3 animate-pulse rounded-sm bg-hairline" />
        <div className="h-3 w-1/2 animate-pulse rounded-sm bg-hairline" />
      </div>
    </div>
  );
}
