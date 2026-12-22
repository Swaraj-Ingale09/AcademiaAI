import { motion } from "framer-motion";
import { FileText, CheckCircle2, Loader2, X, AlertCircle } from "lucide-react";
import { cn } from "@/utils";

export type UploadStage = "uploading" | "processing" | "done" | "error";

interface FileUploadProgressProps {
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

export default function FileUploadProgress({
  fileName,
  fileSize,
  stage,
  uploadProgress,
  error,
  onCancel,
}: FileUploadProgressProps) {
  const isUploading = stage === "uploading";
  const isProcessing = stage === "processing";
  const isDone = stage === "done";
  const isError = stage === "error";

  const displayPercent = isDone ? 100 : isProcessing ? 100 : uploadProgress;

  return (
    <motion.div
      initial={{ opacity: 0, y: 12, scale: 0.97 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      exit={{ opacity: 0, y: -8, scale: 0.97 }}
      transition={{ duration: 0.4, ease: [0.19, 1, 0.22, 1] }}
      className="relative overflow-hidden rounded-2xl border border-slate-200/80 dark:border-white/10 bg-white/80 dark:bg-white/[0.03] backdrop-blur-xl p-5"
    >
      {/* Header */}
      <div className="relative flex items-center gap-4 mb-4">
        <motion.div
          className={cn(
            "relative flex items-center justify-center w-12 h-12 rounded-xl border",
            isError
              ? "bg-red-500/10 dark:bg-red-500/20 border-red-500/10"
              : isDone
              ? "bg-emerald-500/10 dark:bg-emerald-500/20 border-emerald-500/10"
              : "bg-brand-500/10 dark:bg-brand-500/20 border-brand-500/10"
          )}
          animate={
            isUploading
              ? { scale: [1, 1.05, 1] }
              : {}
          }
          transition={{ duration: 2, repeat: Infinity, ease: "easeInOut" }}
        >
          {isDone ? (
            <motion.div
              initial={{ scale: 0, rotate: -180 }}
              animate={{ scale: 1, rotate: 0 }}
              transition={{ type: "spring", stiffness: 300, damping: 20 }}
            >
              <CheckCircle2 className="w-6 h-6 text-emerald-500" />
            </motion.div>
          ) : isError ? (
            <motion.div
              initial={{ scale: 0 }}
              animate={{ scale: 1 }}
              transition={{ type: "spring", stiffness: 300, damping: 20 }}
            >
              <AlertCircle className="w-6 h-6 text-red-500" />
            </motion.div>
          ) : (
            <>
              <FileText className="w-6 h-6 text-brand-500" />
              {isUploading && (
                <motion.div
                  className="absolute inset-0 rounded-xl border-2 border-brand-400/30"
                  animate={{ scale: [1, 1.4], opacity: [0.6, 0] }}
                  transition={{ duration: 1.5, repeat: Infinity, ease: "easeOut" }}
                />
              )}
            </>
          )}
        </motion.div>

        <div className="flex-1 min-w-0">
          <p className="text-sm font-semibold text-slate-900 dark:text-white truncate">
            {fileName}
          </p>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
            {formatSize(fileSize)}
          </p>
        </div>

        {onCancel && !isDone && (
          <motion.button
            initial={{ opacity: 0, scale: 0.8 }}
            animate={{ opacity: 1, scale: 1 }}
            whileHover={{ scale: 1.1 }}
            whileTap={{ scale: 0.9 }}
            onClick={onCancel}
            className="p-1.5 rounded-lg text-slate-400 hover:text-red-500 hover:bg-red-50 dark:hover:bg-red-500/10 transition-colors"
          >
            <X className="w-4 h-4" />
          </motion.button>
        )}
      </div>

      {/* Progress bar */}
      <div className="relative h-2.5 rounded-full bg-slate-100 dark:bg-white/5 overflow-hidden mb-4">
        <motion.div
          className={cn(
            "absolute inset-y-0 left-0 rounded-full",
            isError
              ? "bg-gradient-to-r from-red-500 to-red-400"
              : isDone
              ? "bg-gradient-to-r from-emerald-500 to-emerald-400"
              : "bg-gradient-to-r from-brand-400 via-brand-500 to-accent-400"
          )}
          initial={{ width: "0%" }}
          animate={{ width: `${displayPercent}%` }}
          transition={{ duration: 0.4, ease: "easeOut" }}
        />
        {/* Shimmer during upload */}
        {isUploading && (
          <motion.div
            className="absolute inset-y-0 w-24 bg-gradient-to-r from-transparent via-white/40 to-transparent"
            animate={{ left: ["-24%", "120%"] }}
            transition={{ duration: 1.2, repeat: Infinity, ease: "easeInOut", delay: 0.3 }}
          />
        )}
        {/* Indeterminate stripe during processing */}
        {isProcessing && (
          <div className="absolute inset-0 overflow-hidden rounded-full">
            <motion.div
              className="absolute inset-y-0 w-1/3 bg-gradient-to-r from-transparent via-white/30 to-transparent"
              animate={{ left: ["-33%", "133%"] }}
              transition={{ duration: 1.2, repeat: Infinity, ease: "linear" }}
            />
          </div>
        )}
      </div>

      {/* Status + stages */}
      <div className="relative">
        <div className="flex items-center gap-2 mb-3">
          {(isUploading || isProcessing) && (
            <motion.div
              animate={{ rotate: 360 }}
              transition={{ duration: 1, repeat: Infinity, ease: "linear" }}
            >
              <Loader2 className={cn("w-4 h-4", isUploading ? "text-brand-500" : "text-brand-500")} />
            </motion.div>
          )}
          {isDone && <CheckCircle2 className="w-4 h-4 text-emerald-500" />}
          {isError && <AlertCircle className="w-4 h-4 text-red-500" />}
          <span className="text-xs font-medium text-slate-600 dark:text-slate-300">
            {isUploading && `Uploading... ${uploadProgress}%`}
            {isProcessing && "Server is analyzing your document..."}
            {isDone && "Scan complete"}
            {isError && (error || "Upload failed")}
          </span>
          {isUploading && (
            <span className="text-xs text-slate-400 ml-auto tabular-nums">
              {formatSize(Math.round((uploadProgress / 100) * fileSize))} / {formatSize(fileSize)}
            </span>
          )}
        </div>

        {/* Stage indicators */}
        <div className="flex items-center gap-1.5">
          {[
            { label: "Uploading", active: isUploading, done: isDone || isProcessing || isError },
            { label: "Analyzing", active: isProcessing, done: isDone || isError },
            { label: "Complete", active: isDone, done: false },
          ].map((s, i) => (
            <div key={s.label} className="flex items-center gap-1.5 flex-1">
              <motion.div
                className={cn(
                  "w-2 h-2 rounded-full",
                  s.done
                    ? "bg-emerald-500"
                    : s.active
                    ? "bg-brand-500"
                    : "bg-slate-300 dark:bg-slate-600"
                )}
                animate={s.active ? { scale: [1, 1.4, 1] } : {}}
                transition={{ duration: 1.5, repeat: Infinity }}
              />
              <span
                className={cn(
                  "text-[10px] font-medium",
                  s.done || s.active
                    ? "text-slate-700 dark:text-slate-200"
                    : "text-slate-400 dark:text-slate-500"
                )}
              >
                {s.label}
              </span>
              {i < 2 && (
                <div
                  className={cn(
                    "flex-1 h-px mx-1",
                    s.done ? "bg-emerald-400/50" : "bg-slate-200 dark:bg-white/10"
                  )}
                />
              )}
            </div>
          ))}
        </div>
      </div>
    </motion.div>
  );
}

