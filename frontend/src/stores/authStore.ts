import { create } from "zustand";
import type { User, Tokens, RegisterResponse } from "@/types";
import api from "@/services/api";

// Shared in-flight /auth/profile/ promise — see fetchProfile below.
let profileRequest: Promise<void> | null = null;

interface AuthState {
  user: User | null;
  tokens: Tokens | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (data: {
    email: string;
    username: string;
    password: string;
    password_confirm: string;
    university: string;
    role: string;
  }) => Promise<RegisterResponse>;
  logout: () => Promise<void>;
  fetchProfile: () => Promise<void>;
  updateUser: (user: User) => void;
}

export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  tokens: JSON.parse(localStorage.getItem("tokens") || "null"),
  loading: true,

  login: async (email: string, password: string) => {
    // withCredentials is set on the api instance — the server will set httpOnly cookies
    // automatically on the response. We also store tokens in localStorage for the
    // transition period while all clients are being migrated to cookie-based auth.
    // TODO: Remove localStorage storage once all clients migrated to httpOnly cookies
    const res = await api.post("/auth/login/", { email, password });
    const tokens: Tokens = res.data;
    localStorage.setItem("tokens", JSON.stringify(tokens));
    set({ tokens });
    const profile = await api.get("/auth/profile/");
    set({ user: profile.data });
  },

  register: async (data) => {
    // withCredentials on the api instance ensures the server sets httpOnly cookies.
    // Tokens are also returned in the response body and stored in localStorage for
    // the transition period.
    // TODO: Remove localStorage storage once all clients migrated to httpOnly cookies
    const res = await api.post<RegisterResponse>("/auth/register/", data);
    const tokens: Tokens = res.data.tokens;
    localStorage.setItem("tokens", JSON.stringify(tokens));
    set({ tokens, user: res.data.user });
    return res.data;
  },

  logout: async () => {
    try {
      // Call the server logout endpoint to blacklist the refresh token and clear
      // httpOnly cookies server-side. withCredentials is set on the api instance.
      await api.post("/auth/logout/");
    } catch {
      // Even if the server call fails, clear local state so the user is logged out
    } finally {
      localStorage.removeItem("tokens");
      set({ user: null, tokens: null });
    }
  },

  fetchProfile: () => {
    // One in-flight profile fetch shared by every caller: React StrictMode's
    // double-mount was firing two /auth/profile/ requests per page load.
    // NOTE: the cleanup must be chained with .finally() AFTER the assignment —
    // a finally INSIDE the IIFE runs synchronously on the no-token path and
    // would null the variable before it is ever assigned, permanently pinning
    // a resolved promise and turning every later call into a no-op.
    if (profileRequest) return profileRequest;
    profileRequest = (async () => {
      try {
        const tokens: Tokens | null = JSON.parse(localStorage.getItem("tokens") || "null");
        if (!tokens?.access) {
          set({ loading: false });
          return;
        }
        const res = await api.get("/auth/profile/");
        set({ user: res.data, loading: false });
      } catch (err: any) {
        // Only a real auth failure ends the session. Network errors and rate
        // limits must not wipe credentials — nuking the session on every blip
        // is what fed the profile→refresh→reload loop.
        if (err?.response?.status === 401 || err?.response?.status === 403) {
          localStorage.removeItem("tokens");
          set({ user: null, tokens: null, loading: false });
        } else {
          set({ loading: false });
        }
      }
    })().finally(() => {
      profileRequest = null;
    });
    return profileRequest;
  },

  updateUser: (user) => set({ user }),
}));
