import axios from "axios";
import type { Tokens } from "@/types";
import { API_URL } from "@/config/env";

export { API_URL };

const api = axios.create({
  baseURL: API_URL,
  timeout: 120000,
  headers: { "Content-Type": "application/json" },
  // withCredentials sends httpOnly cookies on every request (cookie-based auth)
  withCredentials: true,
});

let isRefreshing = false;
let failedQueue: { resolve: (token: string) => void; reject: (err: any) => void }[] = [];

const processQueue = (error: any, token: string | null) => {
  failedQueue.forEach((prom) => {
    if (error) {
      prom.reject(error);
    } else {
      prom.resolve(token!);
    }
  });
  failedQueue = [];
};

api.interceptors.request.use((config) => {
  // Attach Authorization header from localStorage for backwards compat.
  // The server's CookieJWTAuthentication will prefer the httpOnly cookie when present.
  const tokens: Tokens | null = JSON.parse(localStorage.getItem("tokens") || "null");
  if (tokens?.access) {
    config.headers.Authorization = `Bearer ${tokens.access}`;
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;
    if (error.response?.status === 401 && !originalRequest._retry) {
      if (isRefreshing) {
        return new Promise((resolve, reject) => {
          failedQueue.push({ resolve, reject });
        }).then((token) => {
          originalRequest.headers.Authorization = `Bearer ${token}`;
          return api(originalRequest);
        });
      }

      originalRequest._retry = true;
      isRefreshing = true;

      try {
        // POST to refresh endpoint with credentials so the httpOnly refresh cookie is sent.
        // The server reads the cookie automatically; no body payload needed for cookie mode.
        // Also send localStorage refresh token in the body as fallback for header-only clients.
        const tokens: Tokens | null = JSON.parse(localStorage.getItem("tokens") || "null");
        const res = await axios.post(
          `${API_URL}/auth/token/refresh/`,
          tokens?.refresh ? { refresh: tokens.refresh } : {},
          { withCredentials: true }
        );

        const newAccessToken: string = res.data.access;

        // Update localStorage access token if we had one stored (backwards compat)
        if (tokens) {
          const newTokens: Tokens = {
            ...tokens,
            access: newAccessToken,
            // Update refresh too if the server rotated it
            ...(res.data.refresh ? { refresh: res.data.refresh } : {}),
          };
          localStorage.setItem("tokens", JSON.stringify(newTokens));
        }

        processQueue(null, newAccessToken);
        originalRequest.headers.Authorization = `Bearer ${newAccessToken}`;
        return api(originalRequest);
      } catch (err) {
        processQueue(err, null);
        // Clear localStorage and redirect to login on failed refresh
        localStorage.removeItem("tokens");
        window.location.href = "/login";
      } finally {
        isRefreshing = false;
      }
    }
    return Promise.reject(error);
  }
);

export interface ScanSubmitResponse {
  scan_id: number | string;
  status: "pending" | "submitted";
  message?: string;
}

export interface ScanStatusResponse {
  id: number;
  scan_id?: string;
  status: "pending" | "processing" | "completed" | "degraded" | "failed";
  document_name?: string;
  overall_score: number;
  ai_generated_score: number;
  word_count: number;
  sentence_count: number;
  scan_duration_ms: number;
  sources_searched: number;
  scanned_at: string;
  matches: {
    id?: number;
    matched_text: string;
    source_url: string;
    source_title: string;
    source_snippet: string;
    similarity_score: number;
    match_type: string;
    position_start?: number;
    position_end?: number;
    confidence: number;
    engine: string;
  }[];
  matches_count?: number;
  ai_result?: { overall_score: number; confidence: number; model_version?: string } | null;
  /** Non-null when an engine stage crashed/timed out — scores are partial. */
  error?: string | null;
}

export const plagiarismApi = {
  submitText: (text: string) =>
    api.post<ScanSubmitResponse>("/plagiarism/check/", { text }),

  submitFile: (file: File, documentName: string, onUploadProgress?: (loaded: number, total: number) => void) => {
    const fd = new FormData();
    fd.append("file", file);
    fd.append("document_name", documentName);
    return api.post<ScanSubmitResponse>("/plagiarism/check/", fd, {
      headers: { "Content-Type": "multipart/form-data" },
      onUploadProgress: onUploadProgress
        ? (e) => { if (e.total) onUploadProgress(e.loaded, e.total); }
        : undefined,
    });
  },

  getScanStatus: (scanId: string, signal?: AbortSignal) =>
    api.get<ScanStatusResponse>(`/plagiarism/status/${scanId}/`, { signal }),

  downloadReport: (scanId: string) =>
    api.get(`/plagiarism/report/${scanId}/download/`, {
      responseType: "blob",
    }),
};

export default api;
