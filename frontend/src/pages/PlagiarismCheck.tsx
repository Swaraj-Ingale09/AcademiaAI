import { useState, useRef } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { usePlagiarismScan, useDownloadReport } from "@/hooks/usePlagiarism";
import {
  Upload,
  FileText,
  Loader2,
  AlertTriangle,
  BarChart3,
  ExternalLink,
  Shield,
  Download,
} from "lucide-react";
import { ScoreRing } from "@/components/ui";
import FileUploadProgress, {
  type UploadStage,
} from "@/components/FileUploadProgress";

type Result = {
  overall_score: number;
  ai_generated_score: number;
  word_count: number;
  sources_searched: number;
  matches: {
    matched_text: string;
    source_url: string;
    source_title: string;
    similarity_score: number;
    engine: string;
  }[];
};

export default function PlagiarismCheck() {
  const [text, setText] = useState("");
  const fileRef = useRef<HTMLInputElement>(null);
  const {
    scanId,
    results,
    error: scanError,
    submitText,
    submitFile,
    reset: resetScan,
    isSubmitting,
    isProcessing,
    isFailed,
  } = usePlagiarismScan();

  const downloadReport = useDownloadReport();

  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [uploadStage, setUploadStage] = useState<UploadStage>("uploading");
  const [uploadProgress, setUploadProgress] = useState(0);
  const [uploadError, setUploadError] = useState<string | undefined>();

  const resetUpload = () => {
    setUploadFile(null);
    setUploadStage("uploading");
    setUploadProgress(0);
    setUploadError(undefined);
  };

  const handleScan = () => {
    if (!text.trim()) return;
    resetUpload();
    submitText.mutate(text);
  };

  const handleFile = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    if (fileRef.current) fileRef.current.value = "";

    resetUpload();
    setUploadFile(file);
    setUploadStage("uploading");
    setUploadProgress(0);
    setUploadError(undefined);

    submitFile.mutate(
      {
        file,
        documentName: file.name,
        onUploadProgress: (loaded, total) => {
          const pct = Math.round((loaded / total) * 100);
          setUploadProgress(pct);
          if (pct >= 100) {
            setUploadStage("processing");
          }
        },
      },
      {
        onSuccess: () => {
          setUploadStage("done");
          setUploadProgress(100);
          setTimeout(() => {
            resetUpload();
          }, 500);
        },
        onError: (err: any) => {
          const errorMsg =
            err?.response?.data?.error ||
            err?.response?.data?.message ||
            err?.response?.data?.detail ||
            "Scan failed";
          setUploadStage("error");
          setUploadProgress(100);
          setUploadError(errorMsg);
          setTimeout(resetUpload, 6000);
        },
      }
    );
  };

  const handleCancel = () => {
    resetUpload();
    resetScan();
  };

  const handleDownloadReport = () => {
    if (scanId) downloadReport.mutate(scanId);
  };

  const result: Result | null =
    results?.status === "completed" || results?.status === "degraded"
      ? {
          overall_score: results.overall_score,
          ai_generated_score: results.ai_generated_score,
          word_count: results.word_count,
          sources_searched: results.sources_searched,
          // Backend always sends `matches`, but guard anyway — an undefined
          // array here previously crashed the whole route.
          matches: (results.matches ?? []).map((m) => ({
            matched_text: m.matched_text,
            source_url: m.source_url,
            source_title: m.source_title,
            similarity_score: m.similarity_score,
            engine: m.engine,
          })),
        }
      : null;

  const loading = isSubmitting || isProcessing;

  return (
    <div className="space-y-5">
      {/* ── Page Header ── */}
      <motion.div
        initial={{ opacity: 0, y: 16 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.4 }}
        className="lens-in"
        style={{ animationDelay: "0.02s" }}
      >
        {/* Folio marker row */}
        <div className="flex items-center gap-3 mb-4">
          <span className="folio-num">01</span>
          <span className="scene-label">integrity <b>plagiarism</b></span>
          <div className="hairline flex-1" />
          <span className="status-pulse" aria-hidden="true" />
        </div>

        <div className="flex items-center gap-4">
          <div className="tool-icon-wrap relative bg-gradient-to-br from-brand-400 to-brand-600 shadow-[0_6px_20px_rgba(201,169,106,0.35)]">
            <Shield className="w-5 h-5 text-white" />
            <span className="absolute top-1.5 right-1.5 w-1.5 h-1.5 rounded-full gold-dot" />
          </div>
          <div>
            <h1 className="page-title font-display tracking-tight">Plagiarism Check</h1>
            <p className="page-subtitle">Multi-source detection with AI similarity scoring</p>
          </div>
        </div>
      </motion.div>

      {/* ── Input Card ── */}
      <motion.div
        initial={{ opacity: 0, y: 16 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.4, delay: 0.05 }}
        className="glass-card glare p-6 lens-in"
        style={{ animationDelay: "0.1s" }}
      >
        {/* Character count header */}
        <div className="flex items-center justify-between mb-3">
          <label className="label mb-0">Your Text</label>
          <span
            className={`text-[11px] font-semibold tabular-nums transition-colors duration-150 ${
              text.length === 0
                ? "text-surface-400"
                : text.length < 100
                ? "text-accent-600 dark:text-accent-400"
                : "text-emerald-500"
            }`}
          >
            {text.length.toLocaleString()} chars
            {text.length > 0 && text.length < 100 && (
              <span className="text-surface-400 font-normal ml-1">
                ({100 - text.length} more needed)
              </span>
            )}
          </span>
        </div>

        <textarea
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="Paste your text here — minimum 100 characters for accurate results…"
          className="textarea-field min-h-[180px]"
        />

        {/* Action buttons */}
        <div className="flex flex-wrap items-center gap-3 mt-4">
          <button
            onClick={handleScan}
            disabled={loading || text.length < 100}
            className="pill glare disabled:opacity-40 disabled:pointer-events-none"
          >
            {isSubmitting && !uploadFile ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <BarChart3 className="w-4 h-4" />
            )}
            Scan Text
          </button>

          <input
            ref={fileRef}
            type="file"
            accept=".txt,.pdf,.doc,.docx"
            className="hidden"
            onChange={handleFile}
          />

          <button
            onClick={() => fileRef.current?.click()}
            disabled={loading}
            className="btn-secondary glare"
          >
            <Upload className="w-4 h-4" />
            Upload File
          </button>
        </div>

        {/* Submitting inline indicator */}
        <AnimatePresence>
          {isSubmitting && !uploadFile && (
            <motion.div
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -6 }}
              className="mt-4 flex items-center gap-2 text-sm text-brand-500"
            >
              <Loader2 className="w-4 h-4 animate-spin" />
              <span>Submitting scan…</span>
            </motion.div>
          )}
        </AnimatePresence>

        {/* Processing indeterminate bar */}
        <AnimatePresence>
          {isProcessing && (
            <motion.div
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -6 }}
              className="mt-4"
            >
              <div className="flex items-center justify-between mb-2">
                <span className="flex items-center gap-2 text-sm font-medium text-brand-500">
                  <Loader2 className="w-4 h-4 animate-spin" />
                  Scanning across multiple sources…
                </span>
              </div>
              {/* Indeterminate progress track */}
              <div className="relative w-full h-1.5 rounded-full bg-surface-200 dark:bg-white/10 overflow-hidden">
                <motion.div
                  className="absolute top-0 left-0 h-full w-1/3 rounded-full bg-gradient-to-r from-brand-400 via-brand-500 to-accent-400"
                  animate={{ x: ["−33%", "400%"] }}
                  transition={{ duration: 1.6, repeat: Infinity, ease: "linear" }}
                />
              </div>
            </motion.div>
          )}
        </AnimatePresence>

        {/* Error state */}
        <AnimatePresence>
          {isFailed && scanError && (
            <motion.div
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -6 }}
              className="mt-4"
            >
              <span className="badge-danger gap-1.5">
                <AlertTriangle className="w-3 h-3" />
                {scanError}
              </span>
            </motion.div>
          )}
        </AnimatePresence>

        {/* File upload progress */}
        <AnimatePresence>
          {uploadFile && (
            <motion.div
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -8 }}
              className="mt-4"
            >
              <FileUploadProgress
                fileName={uploadFile.name}
                fileSize={uploadFile.size}
                stage={uploadStage}
                uploadProgress={uploadProgress}
                error={uploadError}
                onCancel={handleCancel}
              />
            </motion.div>
          )}
        </AnimatePresence>
      </motion.div>

      {/* ── Results ── */}
      <AnimatePresence>
        {result && (
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -16 }}
            transition={{ duration: 0.45 }}
            className="space-y-5"
          >
            {/* Download PDF — top-right */}
            <div className="flex justify-end">
              <button
                onClick={handleDownloadReport}
                disabled={!scanId || downloadReport.isPending}
                className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl font-semibold text-sm text-white
                  bg-gradient-to-r from-brand-500 to-brand-600
                  shadow-[0_4px_14px_rgba(201,169,106,0.3)]
                  hover:shadow-[0_6px_20px_rgba(201,169,106,0.4)]
                  hover:brightness-110
                  active:scale-[0.97]
                  transition-all duration-200
                  glare
                  disabled:opacity-40 disabled:pointer-events-none"
              >
                {downloadReport.isPending ? (
                  <Loader2 className="w-4 h-4 animate-spin" />
                ) : (
                  <Download className="w-4 h-4" />
                )}
                Download PDF Report
              </button>
            </div>

            {/* Score Cards */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              {/* Plagiarism Score */}
              <motion.div
                initial={{ opacity: 0, scale: 0.96 }}
                animate={{ opacity: 1, scale: 1 }}
                transition={{ delay: 0.08, duration: 0.4 }}
                className="glass-card p-6 lens-in"
                style={{ animationDelay: "0.18s" }}
              >
                <p className="section-label mb-4">Plagiarism Score</p>
                <div className="flex items-center gap-5">
                  <ScoreRing score={result.overall_score} size={72} strokeWidth={6} />
                  <div className="flex-1 min-w-0">
                    <p className="text-3xl font-bold font-display grad-text leading-none">
                      {result.overall_score.toFixed(1)}
                      <span className="text-lg font-semibold text-surface-400 ml-0.5">%</span>
                    </p>
                    <p className="text-xs text-surface-500 dark:text-surface-400 mt-1.5">
                      {result.overall_score < 15
                        ? "✓ Original content"
                        : result.overall_score < 40
                        ? "⚠ Moderate similarity"
                        : "✗ High similarity detected"}
                    </p>
                  </div>
                </div>
                <div className="mt-4 progress-bar dark:bg-white/10">
                  <motion.div
                    className={`progress-fill ${
                      result.overall_score < 15
                        ? "bg-gradient-to-r from-emerald-500 to-emerald-400"
                        : result.overall_score < 40
                        ? "bg-gradient-to-r from-brand-500 to-accent-400"
                        : "bg-gradient-to-r from-red-500 to-red-400"
                    }`}
                    initial={{ width: "0%" }}
                    animate={{ width: `${result.overall_score}%` }}
                    transition={{ duration: 1, delay: 0.25, ease: [0.19, 1, 0.22, 1] }}
                  />
                </div>
              </motion.div>

              {/* AI Generated Score */}
              <motion.div
                initial={{ opacity: 0, scale: 0.96 }}
                animate={{ opacity: 1, scale: 1 }}
                transition={{ delay: 0.14, duration: 0.4 }}
                className="glass-card p-6 lens-in"
                style={{ animationDelay: "0.24s" }}
              >
                <p className="section-label mb-4">AI-Generated Score</p>
                <div className="flex items-center gap-5">
                  <ScoreRing score={result.ai_generated_score} size={72} strokeWidth={6} />
                  <div className="flex-1 min-w-0">
                    <p className="text-3xl font-bold font-display grad-text leading-none">
                      {result.ai_generated_score.toFixed(1)}
                      <span className="text-lg font-semibold text-surface-400 ml-0.5">%</span>
                    </p>
                    <p className="text-xs text-surface-500 dark:text-surface-400 mt-1.5">
                      {result.ai_generated_score < 20
                        ? "✓ Likely human-written"
                        : result.ai_generated_score < 50
                        ? "⚠ Possible AI content"
                        : "✗ Likely AI-generated"}
                    </p>
                  </div>
                </div>
                <div className="mt-4 progress-bar dark:bg-white/10">
                  <motion.div
                    className={`progress-fill ${
                      result.ai_generated_score < 20
                        ? "bg-gradient-to-r from-emerald-500 to-emerald-400"
                        : result.ai_generated_score < 50
                        ? "bg-gradient-to-r from-brand-500 to-accent-400"
                        : "bg-gradient-to-r from-red-500 to-red-400"
                    }`}
                    initial={{ width: "0%" }}
                    animate={{ width: `${result.ai_generated_score}%` }}
                    transition={{ duration: 1, delay: 0.35, ease: [0.19, 1, 0.22, 1] }}
                  />
                </div>
              </motion.div>
            </div>

            {/* Stats Row */}
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              transition={{ delay: 0.2 }}
              className="glass-card px-6 py-4 lens-in"
              style={{ animationDelay: "0.3s" }}
            >
              <div className="flex items-center justify-center gap-8 text-center">
                <div>
                  <p className="text-lg font-bold font-display grad-text tabular-nums">
                    {result.word_count?.toLocaleString() ?? "—"}
                  </p>
                  <p className="section-label mt-0.5">Words</p>
                </div>
                <div className="grad-rule-v w-px h-8 flex-shrink-0" />
                <div>
                  <p className="text-lg font-bold font-display grad-text tabular-nums">
                    {result.sources_searched ?? 0}
                  </p>
                  <p className="section-label mt-0.5">Sources Searched</p>
                </div>
                <div className="grad-rule-v w-px h-8 flex-shrink-0" />
                <div>
                  <p className="text-lg font-bold font-display grad-text tabular-nums">
                    {result.matches?.length ?? 0}
                  </p>
                  <p className="section-label mt-0.5">Matches Found</p>
                </div>
              </div>
            </motion.div>

            {/* Matches List */}
            {result.matches && result.matches.length > 0 && (
              <motion.div
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.25 }}
                className="glass-card p-6 lens-in"
                style={{ animationDelay: "0.34s" }}
              >
                <div className="flex items-center gap-2 mb-5">
                  <AlertTriangle className="w-4 h-4 text-accent-600 dark:text-accent-400 flex-shrink-0" />
                  <h3 className="font-bold font-display tracking-tight text-surface-900 dark:text-white">
                    Detected Matches
                  </h3>
                  <span className="badge bg-accent-50 text-accent-700 border border-accent-200/60 dark:bg-accent-500/10 dark:text-accent-300 dark:border-accent-500/20 ml-auto">
                    {result.matches.length} found
                  </span>
                </div>

                <div className="space-y-3">
                  {result.matches.map((m, i) => (
                    <motion.div
                      key={i}
                      initial={{ opacity: 0, y: 8 }}
                      animate={{ opacity: 1, y: 0 }}
                      transition={{ delay: 0.3 + i * 0.05 }}
                      className="result-item"
                    >
                      {/* Quoted text */}
                      <div className="flex-1 min-w-0">
                        <p className="text-sm text-surface-700 dark:text-surface-300 line-clamp-3 leading-relaxed">
                          <span className="text-surface-400 select-none">&ldquo;</span>
                          {m.matched_text}
                          <span className="text-surface-400 select-none">&rdquo;</span>
                        </p>
                        {/* Source row */}
                        <div className="mt-2 flex items-center gap-2 text-xs text-surface-400">
                          <FileText className="w-3 h-3 flex-shrink-0" />
                          <span className="truncate">{m.source_title || m.engine}</span>
                          {m.source_url && (
                            <a
                              href={m.source_url}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="flex-shrink-0 text-brand-500 hover:text-brand-600 transition-colors"
                              aria-label="Open source"
                            >
                              <ExternalLink className="w-3 h-3" />
                            </a>
                          )}
                        </div>
                      </div>

                      {/* Similarity badge */}
                      <span
                        className={`flex-shrink-0 text-xs font-bold px-3 py-1.5 rounded-full ${
                          m.similarity_score > 70
                            ? "bg-red-50 text-red-600 border border-red-200/60 dark:bg-red-500/10 dark:text-red-400 dark:border-red-500/20"
                            : "bg-accent-50 text-accent-700 border border-accent-200/60 dark:bg-accent-500/10 dark:text-accent-300 dark:border-accent-500/20"
                        }`}
                      >
                        {m.similarity_score.toFixed(0)}%
                      </span>
                    </motion.div>
                  ))}
                </div>
              </motion.div>
            )}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
