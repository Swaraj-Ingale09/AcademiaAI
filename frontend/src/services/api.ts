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

// ─── Auth-loop guards ────────────────────────────────────────────────────────
// A 401 from these endpoints is an expected answer (wrong password, dead
// session) — attempting a refresh for them is pointless, and redirecting
// would reload the very page the user is on.
const AUTH_ENDPOINTS = [
  "/auth/login/",
  "/auth/register/",
  "/auth/token/refresh/",
  "/auth/logout/",
  "/auth/password",
];

// Pages where a failed refresh must never trigger a navigation: assigning
// window.location.href on /login reloads it, the remount re-fires the
// profile fetch, and that reload loop is what flooded the backend terminal.
const AUTH_PAGES = ["/login", "/register", "/forgot-password", "/verify-email"];

// One failed refresh suppresses further refresh attempts for this long, so a
// dead session produces at most one refresh per window instead of ~5/second.
// Re-armed automatically by any successful response (or a later success).
const REFRESH_BACKOFF_MS = 30_000;
let refreshFailedAt = 0;

const isAuthEndpoint = (url?: string) =>
  !!url && AUTH_ENDPOINTS.some((p) => url.includes(p));

const onAuthPage = () =>
  AUTH_PAGES.some((p) => window.location.pathname.startsWith(p));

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
  (response) => {
    // Any success means the session works — re-arm refresh attempts.
    refreshFailedAt = 0;
    return response;
  },
  async (error) => {
    const originalRequest = error.config;
    const status = error.response?.status;
    if (status === 401 && !originalRequest._retry && !isAuthEndpoint(originalRequest?.url)) {
      // Backoff window after a failed refresh: reject immediately without
      // hitting the refresh endpoint or navigating anywhere.
      if (refreshFailedAt && Date.now() - refreshFailedAt < REFRESH_BACKOFF_MS) {
        return Promise.reject(error);
      }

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
      } catch (err: any) {
        processQueue(err, null);
        refreshFailedAt = Date.now();
        const errStatus = err?.response?.status;
        // 401/403 = the refresh credential is genuinely dead: drop the
        // localStorage fallback and leave the page. Anything else (429 rate
        // limit, 5xx, network blip) is transient — keep the credentials and
        // just back off, or a single blip would log everyone out.
        if (errStatus === 401 || errStatus === 403) {
          localStorage.removeItem("tokens");
          if (!onAuthPage()) {
            window.location.href = "/login";
          }
        }
      } finally {
        isRefreshing = false;
      }
    }

    // Email-verification gate: every AI feature returns 403 with this message
    // until the user verifies. Send them to the recovery page instead of
    // letting each feature fail with a dead-end toast.
    if (error.response?.status === 403) {
      const data = error.response?.data;
      const msg = String(data?.detail || data?.message || "").toLowerCase();
      if (msg.includes("verify your email")) {
        const path = window.location.pathname;
        if (path !== "/verify-email-required" && !path.startsWith("/verify-email")) {
          window.location.assign("/verify-email-required");
        }
      }
    }
    return Promise.reject(error);
  }
);

export interface ScanSubmitResponse {
  scan_id: string;
  status: "submitted";
}

export interface ScanStatusResponse {
  scan_id: string;
  status: "processing" | "completed" | "failed";
  overall_score: number;
  ai_generated_score: number;
  word_count: number;
  sentence_count: number;
  scan_duration_ms: number;
  sources_searched: number;
  scanned_at: string;
  matches: {
    matched_text: string;
    source_url: string;
    source_title: string;
    source_snippet: string;
    similarity_score: number;
    match_type: string;
    confidence: number;
    engine: string;
  }[];
  error?: string;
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
