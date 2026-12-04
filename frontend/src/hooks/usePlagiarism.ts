import { useState, useCallback, useRef, useEffect } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import toast from "react-hot-toast";
import api, { plagiarismApi } from "@/services/api";
import type { ScanStatusResponse } from "@/services/api";
import { queryKeys } from "./queryKeys";

export type ScanStatus = "idle" | "submitting" | "processing" | "completed" | "failed";

export interface ScanState {
  status: ScanStatus;
  scanId: string | null;
  results: ScanStatusResponse | null;
  error: string | null;
}

export function useScanState() {
  const [state, setState] = useState<ScanState>({
    status: "idle",
    scanId: null,
    results: null,
    error: null,
  });

  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const scanIdRef = useRef<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const stopPolling = useCallback(() => {
    abortRef.current?.abort();
    if (intervalRef.current) {
      clearInterval(intervalRef.current);
      intervalRef.current = null;
    }
  }, []);

  const reset = useCallback(() => {
    stopPolling();
    scanIdRef.current = null;
    setState({ status: "idle", scanId: null, results: null, error: null });
  }, [stopPolling]);

  const pollScan = useCallback(
    (scanId: string) => {
      stopPolling();
      abortRef.current = new AbortController();
      scanIdRef.current = scanId;
      setState((prev) => ({ ...prev, status: "processing", scanId }));

      intervalRef.current = setInterval(async () => {
        if (abortRef.current?.signal.aborted) return;

        try {
          const { data } = await plagiarismApi.getScanStatus(scanId, abortRef.current?.signal);
          if (data.status === "completed") {
            stopPolling();
            setState({ status: "completed", scanId, results: data, error: null });
            toast.success(`Scan complete — ${(100 - data.overall_score).toFixed(1)}% unique`);
          } else if (data.status === "failed") {
            stopPolling();
            setState({
              status: "failed",
              scanId,
              results: data,
              error: data.error || "Scan failed",
            });
            toast.error(data.error || "Scan failed");
          }
        } catch (err: any) {
          // Ignore errors caused by deliberate abort (unmount)
          if (err?.name === "CanceledError" || err?.name === "AbortError") return;
          stopPolling();
          setState((prev) => ({
            ...prev,
            status: "failed",
            error: "Failed to fetch scan status",
          }));
          toast.error("Failed to fetch scan status");
        }
      }, 2000);
    },
    [stopPolling]
  );

  useEffect(() => {
    return () => {
      stopPolling();
    };
  }, [stopPolling]);

  return {
    state,
    reset,
    pollScan,
    setSubmitting: useCallback(() => {
      setState({ status: "submitting", scanId: null, results: null, error: null });
    }, []),
  };
}

export function usePlagiarismScan() {
  const { state, reset, pollScan, setSubmitting } = useScanState();

  const submitText = useMutation({
    mutationFn: async (text: string) => {
      setSubmitting();
      const { data } = await plagiarismApi.submitText(text);
      return data;
    },
    onSuccess: (data) => {
      pollScan(data.scan_id);
    },
    onError: (err: any) => {
      const msg =
        err.response?.data?.message ||
        err.response?.data?.detail ||
        err.response?.data?.error ||
        "Scan failed";
      toast.error(msg);
      setStateDirect({ status: "failed", scanId: null, results: null, error: msg });
    },
  });

  const submitFile = useMutation({
    mutationFn: async ({
      file,
      documentName,
      onUploadProgress,
    }: {
      file: File;
      documentName: string;
      onUploadProgress?: (loaded: number, total: number) => void;
    }) => {
      setSubmitting();
      const { data } = await plagiarismApi.submitFile(file, documentName, onUploadProgress);
      return data;
    },
    onSuccess: (data) => {
      pollScan(data.scan_id);
    },
    onError: (err: any) => {
      const msg =
        err.response?.data?.message ||
        err.response?.data?.detail ||
        err.response?.data?.error ||
        "Scan failed";
      toast.error(msg);
    },
  });

  const [directState, setStateDirect] = useState<ScanState | null>(null);

  const currentState: ScanState = directState || state;

  return {
    ...currentState,
    submitText,
    submitFile,
    reset: () => {
      reset();
      setStateDirect(null);
      submitText.reset();
      submitFile.reset();
    },
    isSubmitting: currentState.status === "submitting" || submitText.isPending || submitFile.isPending,
    isProcessing: currentState.status === "processing",
    isCompleted: currentState.status === "completed",
    isFailed: currentState.status === "failed",
  };
}

export function useDownloadReport() {
  return useMutation({
    mutationFn: async (scanId: string) => {
      const { data } = await plagiarismApi.downloadReport(scanId);
      const url = window.URL.createObjectURL(data as Blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `plagiarism-report-${scanId}.pdf`;
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      window.URL.revokeObjectURL(url);
    },
    onError: () => {
      toast.error("Failed to download report");
    },
  });
}

export function usePlagiarismHistory() {
  return useQuery({
    queryKey: queryKeys.plagiarism.history(),
    queryFn: async () => {
      const { data } = await api.get("/plagiarism/history/");
      return data.results || data;
    },
  });
}
