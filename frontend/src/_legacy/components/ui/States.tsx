import { type ReactNode } from "react";
import { FileText, TriangleAlert, Wand2, RotateCw } from "lucide-react";

interface StateProps {
  title: string;
  description?: string;
  icon?: ReactNode;
  action?: { label: string; onClick: () => void };
}

function StateCard({ title, description, icon, action, role }: StateProps & { role: "status" | "alert" }) {
  return (
    <div role={role} className="glass-card flex flex-col items-center gap-3 p-8 text-center">
      <span className="stat-icon bg-brand-50 text-brand-700 dark:bg-brand-900/40 dark:text-brand-200" aria-hidden="true">
        {icon}
      </span>
      <p className="font-display text-lg text-surface-900 dark:text-[#F4EFE4]">{title}</p>
      {description && (
        <p className="max-w-[46ch] text-sm leading-relaxed text-surface-500 dark:text-surface-400">{description}</p>
      )}
      {action && (
        <button type="button" onClick={action.onClick} className="btn-secondary btn-sm mt-1">
          <RotateCw className="h-3.5 w-3.5" aria-hidden="true" />
          {action.label}
        </button>
      )}
    </div>
  );
}

export function EmptyState({ title, description, icon }: StateProps) {
  return (
    <StateCard
      role="status"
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
      title={title}
      description={description}
      action={action}
      icon={icon ?? <TriangleAlert className="h-5 w-5" aria-hidden="true" />}
    />
  );
}

export function LoadingState({ title, description }: { title: string; description?: string }) {
  return (
    <div role="status" aria-live="polite" className="glass-card space-y-4 p-8">
      <div className="flex items-center gap-3">
        <Wand2 className="h-5 w-5 animate-pulse text-brand-600 dark:text-brand-300" aria-hidden="true" />
        <p className="font-display text-lg text-surface-900 dark:text-[#F4EFE4]">{title}</p>
      </div>
      {description && <p className="text-sm text-surface-500 dark:text-surface-400">{description}</p>}
      {/* restrained scanning shimmer: one surface, no full-screen effects */}
      <div className="skeleton h-3 w-3/4" aria-hidden="true" />
      <div className="skeleton h-3 w-2/3" aria-hidden="true" />
      <div className="skeleton h-3 w-1/2" aria-hidden="true" />
    </div>
  );
}
