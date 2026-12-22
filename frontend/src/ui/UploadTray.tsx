import { motion } from "framer-motion";
import { FileText, CheckCircle2, Loader2, X, AlertCircle } from "lucide-react";
import { cn } from "@/utils";

export type UploadStage = "uploading" | "processing" | "done" | "error";

interface UploadTrayProps {
  fileName: string;
  fileSize: number;
  stage: UploadStage;
  uploadProgress: number;
  error?: string;
  onCancel?: () => void;
}

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

/**
 * DESIGN.md `UploadTray` — one file, one row, one progress hairline.
 * Ink bar while working, lime when checked, flag on failure.
 */
export default function UploadTray({
  fileName,
  fileSize,
  stage,
  uploadProgress,
  error,
  onCancel,
}: UploadTrayProps) {
  const isUploading = stage === "uploading";
  const isProcessing = stage === "processing";
  const isDone = stage === "done";
  const isError = stage === "error";
  const displayPercent = isDone || isProcessing ? 100 : uploadProgress;

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -8 }}
      transition={{ duration: 0.26, ease: [0.16, 1, 0.3, 1] }}
      className="rounded-lg border border-hairline bg-surface p-lg"
    >
      {/* File row */}
      <div className="mb-md flex items-center gap-md">
        <span
          className={cn(
            "flex h-11 w-11 shrink-0 items-center justify-center rounded-md border border-hairline bg-raised",
            isError ? "text-flag" : isDone ? "text-[var(--proof-text)]" : "text-muted"
          )}
          aria-hidden="true"
        >
          {isDone ? (
            <CheckCircle2 className="h-5 w-5" />
          ) : isError ? (
            <AlertCircle className="h-5 w-5" />
          ) : (
            <FileText className="h-5 w-5" />
          )}
        </span>

        <div className="min-w-0 flex-1">
          <p className="truncate text-body-sm font-medium text-ink">{fileName}</p>
          <p className="text-mono text-muted tabular-nums">{formatSize(fileSize)}</p>
        </div>

        {onCancel && !isDone && !isError && (
          <button
            type="button"
            onClick={onCancel}
            aria-label="Cancel upload"
            className="rounded-md p-xs text-muted transition-colors duration-quick ease-ease hover:text-flag"
          >
            <X className="h-4 w-4" />
          </button>
        )}
      </div>

      {/* Progress hairline */}
      <div className="mb-md h-1 w-full overflow-hidden rounded-pill bg-raised">
        <motion.div
          className={cn(
            "h-full rounded-pill",
            isError ? "bg-flag" : isDone ? "bg-[var(--proof-text)]" : "bg-ink"
          )}
          initial={{ width: "0%" }}
          animate={{ width: `${displayPercent}%` }}
          transition={{ duration: 0.26, ease: [0.16, 1, 0.3, 1] }}
        />
      </div>

      {/* Status */}
      <div className="flex items-center gap-xs text-body-sm text-muted">
        {(isUploading || isProcessing) && <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />}
        <span>
          {isUploading && `Uploading… ${uploadProgress}%`}
          {isProcessing && "Analyzing document…"}
          {isDone && "Scan complete"}
          {isError && (error || "Upload failed")}
        </span>
        {isUploading && (
          <span className="ml-auto tabular-nums">
            {formatSize(Math.round((uploadProgress / 100) * fileSize))} / {formatSize(fileSize)}
          </span>
        )}
      </div>

      {/* Stage track */}
      <div className="mt-md flex items-center gap-xs" aria-hidden="true">
        {[
          { label: "Uploading", active: isUploading, done: isDone || isProcessing || isError },
          { label: "Analyzing", active: isProcessing, done: isDone || isError },
          { label: "Complete", active: isDone, done: false },
        ].map((s, i) => (
          <div key={s.label} className="flex min-w-0 flex-1 items-center gap-xs">
            <span
              className={cn(
                "h-1.5 w-1.5 shrink-0 rounded-full",
                s.done
                  ? "bg-[var(--proof-text)]"
                  : s.active
                    ? "bg-muted"
                    : "bg-hairline"
              )}
            />
            <span
              className={cn(
                "hidden text-label sm:inline",
                s.done || s.active ? "text-ink" : "text-muted"
              )}
            >
              {s.label}
            </span>
            {i < 2 && <span className="mx-xs h-px min-w-2 flex-1 bg-hairline" />}
          </div>
        ))}
      </div>
    </motion.div>
  );
}
