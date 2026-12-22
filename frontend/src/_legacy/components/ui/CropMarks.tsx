/**
 * Registration crop marks — the raw print-proof artifact of the Ink & Proof
 * system. Every paper sheet on the bench carries them: four gold hairline
 * corners that read as a document registered for scanning, not decoration.
 */
export default function CropMarks({ tone = "gold" }: { tone?: "gold" | "blue" }) {
  const color = tone === "gold" ? "border-[#8A6E33]/70 dark:border-[#CBA35B]/60" : "border-[#8A6E33]/70 dark:border-[#C9A96A]/60";
  const base = `pointer-events-none absolute h-3.5 w-3.5 ${color}`;
  return (
    <>
      <span aria-hidden="true" className={`${base} -left-2 -top-2 border-l border-t`} />
      <span aria-hidden="true" className={`${base} -right-2 -top-2 border-r border-t`} />
      <span aria-hidden="true" className={`${base} -bottom-2 -left-2 border-b border-l`} />
      <span aria-hidden="true" className={`${base} -bottom-2 -right-2 border-b border-r`} />
    </>
  );
}
