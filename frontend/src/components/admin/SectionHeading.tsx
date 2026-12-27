/**
 * Folio-style section heading shared by the admin console panels:
 * a numbered folio marker, a scene label on a hairline rule, then the
 * section title + subtitle.
 */
export default function SectionHeading({
  folio,
  scene,
  title,
  subtitle,
  delay = 0,
}: {
  folio: string;
  scene: string;
  title: string;
  subtitle: string;
  delay?: number;
}) {
  return (
    <div className="mb-5 lens-in" style={{ animationDelay: `${delay}s` }}>
      <div className="flex items-center gap-4 mb-3">
        <span className="folio-num">{folio}</span>
        <span className="scene-label">
          <b>{scene}</b>
        </span>
        <div className="hairline flex-1" />
      </div>
      <h2 className="display font-display text-base font-bold text-surface-900 dark:text-white tracking-tight">
        {title}
      </h2>
      <p className="text-xs text-surface-400 dark:text-surface-500 mt-0.5">{subtitle}</p>
    </div>
  );
}
