import { useEffect, lazy, Suspense } from "react";
import { BrowserRouter, Routes, Route, Navigate, useNavigate } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { Toaster } from "react-hot-toast";
import { AlertTriangle, RefreshCw } from "lucide-react";
import { useAuthStore } from "@/stores/authStore";
import { useThemeStore } from "@/stores/themeStore";
import Layout from "@/components/Layout";
import ErrorBoundary from "@/components/ErrorBoundary";
import Preloader from "@/components/Preloader";
import CustomCursor from "@/components/effects/CustomCursor";
import PerfOverlay from "@/components/effects/PerfOverlay";
import NotFound from "@/pages/NotFound";

const Landing = lazy(() => import("@/pages/Landing"));
const Login = lazy(() => import("@/pages/Login"));
const Register = lazy(() => import("@/pages/Register"));
const VerifyEmail = lazy(() => import("@/pages/VerifyEmail"));
const EmailVerificationRequired = lazy(() => import("@/pages/EmailVerificationRequired"));
const ForgotPassword = lazy(() => import("@/pages/ForgotPassword"));
const ResetPassword = lazy(() => import("@/pages/ResetPassword"));
const Dashboard = lazy(() => import("@/pages/Dashboard"));
const PlagiarismCheck = lazy(() => import("@/pages/PlagiarismCheck"));
const AIDetector = lazy(() => import("@/pages/AIDetector"));
const Paraphraser = lazy(() => import("@/pages/Paraphraser"));
const GrammarChecker = lazy(() => import("@/pages/GrammarChecker"));
const Humanizer = lazy(() => import("@/pages/Humanizer"));
const FormatVerifier = lazy(() => import("@/pages/FormatVerifier"));
const Citations = lazy(() => import("@/pages/Citations"));
const ResearchSearch = lazy(() => import("@/pages/ResearchSearch"));
const WritingAnalysis = lazy(() => import("@/pages/WritingAnalysis"));
const DocumentCompare = lazy(() => import("@/pages/DocumentCompare"));
const ScanHistory = lazy(() => import("@/pages/ScanHistory"));

/* Warm the hero's WebGL chunk (~870 kB) from the very first module eval so it
   downloads *alongside* the Landing chunk instead of serialising after it.
   Measured on the prod build: hero mounts at 1397ms with this vs 1822ms
   without, and the scene reveals at 2358ms vs 3446ms. */
void import("@/scenes/HeroScene");

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 5 * 60 * 1000,
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

function PageLoader() {
  return (
    <div className="h-screen flex items-center justify-center bg-surface-50 dark:bg-[#0b0e18]">
      <div className="flex flex-col items-center gap-5">
        {/* Logo mark */}
        <div className="relative">
          <div className="w-14 h-14 rounded-2xl bg-gradient-to-br from-brand-600 to-brand-600 flex items-center justify-center shadow-glow-brand">
            <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
              <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2" />
            </svg>
          </div>
          {/* Glow ring */}
          <div className="absolute inset-0 rounded-2xl bg-brand-500/20 blur-lg -z-10 scale-150" />
        </div>
        {/* Spinner */}
        <div className="w-6 h-6 border-2 border-surface-200 dark:border-surface-700 border-t-brand-500 rounded-full animate-spin" />
        {/* Label */}
        <p className="text-sm font-medium text-surface-400 dark:text-surface-500 tracking-wide">
          Loading…
        </p>
      </div>
    </div>
  );
}

/**
 * Minimal inline error card shown when a single page crashes.
 * The rest of the app (nav, layout) stays intact.
 */
function RouteErrorFallback() {
  const navigate = useNavigate();

  return (
    <div className="flex items-center justify-center py-16 px-4">
      <div className="glass-card p-8 max-w-sm w-full text-center">
        {/* Icon */}
        <div className="w-12 h-12 rounded-xl bg-gradient-to-br from-red-500/20 to-rose-600/10 border border-red-500/20 flex items-center justify-center mx-auto mb-4 shadow-[0_0_24px_rgba(239,68,68,0.10)]">
          <AlertTriangle className="w-6 h-6 text-red-500" aria-hidden="true" />
        </div>

        <h2 className="text-lg font-bold gradient-text mb-1">Page Error</h2>
        <p className="text-sm text-surface-500 dark:text-surface-400 mb-6 leading-relaxed">
          This page ran into a problem. You can try again or go back to the
          dashboard.
        </p>

        <div className="flex items-center justify-center gap-3">
          <button
            onClick={() => window.location.reload()}
            className="btn-primary inline-flex items-center gap-2"
            aria-label="Reload page to try again"
          >
            <RefreshCw className="w-4 h-4" aria-hidden="true" />
            Try Again
          </button>
          <button
            onClick={() => navigate("/dashboard")}
            className="btn-ghost inline-flex items-center gap-2"
            aria-label="Go to Dashboard"
          >
            Go to Dashboard
          </button>
        </div>
      </div>
    </div>
  );
}

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuthStore();
  if (loading) return <PageLoader />;
  return user ? <>{children}</> : <Navigate to="/login" />;
}

function PublicRoute({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuthStore();
  if (loading) return <PageLoader />;
  return user ? <Navigate to="/dashboard" /> : <>{children}</>;
}

export default function App() {
  /* Selector subscriptions: profile/theme state changes must NOT
     re-render the whole route tree (a full landing re-render is
     tens of ms of main-thread work at exactly the wrong moment). */
  const fetchProfile = useAuthStore((s) => s.fetchProfile);
  const theme = useThemeStore((s) => s.theme);

  useEffect(() => {
    document.documentElement.classList.remove("light", "dark");
    document.documentElement.classList.add(theme);
  }, [theme]);

  useEffect(() => {
    fetchProfile();
  }, [fetchProfile]);

  return (
    <ErrorBoundary>
      <QueryClientProvider client={queryClient}>
        <BrowserRouter>
          {/* Cinematic layer: cold-open preloader + film grain + custom cursor */}
          <Preloader />
          <CustomCursor />
          {/* Frame meter for QA: open any page with ?perf=1 */}
          {window.location.search.includes("perf=1") && <PerfOverlay />}
          <div className="dotfield" aria-hidden="true" />
          <Suspense fallback={<PageLoader />}>
            <Routes>
              {/* ── Public routes (no per-route boundary needed) ── */}
              {/* Landing is public for everyone — signed-in users browse it
                  too (nav then shows only "Get started"); PublicRoute stays
                  on login/register/forgot-password so authed users skip them */}
              <Route path="/" element={<Landing />} />
              <Route path="/login" element={<PublicRoute><Login /></PublicRoute>} />
              <Route path="/register" element={<PublicRoute><Register /></PublicRoute>} />
              <Route path="/verify-email/:token" element={<VerifyEmail />} />
              {/* 403 recovery target — reachable signed-in or signed-out */}
              <Route path="/verify-email-required" element={<EmailVerificationRequired />} />
              <Route path="/forgot-password" element={<PublicRoute><ForgotPassword /></PublicRoute>} />
              <Route path="/reset-password/:token" element={<ResetPassword />} />

              {/* ── Protected routes — each page wrapped in its own ErrorBoundary ── */}
              <Route path="/dashboard" element={
                <ProtectedRoute>
                  <Layout>
                    <ErrorBoundary fallback={<RouteErrorFallback />}>
                      <Dashboard />
                    </ErrorBoundary>
                  </Layout>
                </ProtectedRoute>
              } />

              <Route path="/plagiarism" element={
                <ProtectedRoute>
                  <Layout>
                    <ErrorBoundary fallback={<RouteErrorFallback />}>
                      <PlagiarismCheck />
                    </ErrorBoundary>
                  </Layout>
                </ProtectedRoute>
              } />

              <Route path="/ai-detection" element={
                <ProtectedRoute>
                  <Layout>
                    <ErrorBoundary fallback={<RouteErrorFallback />}>
                      <AIDetector />
                    </ErrorBoundary>
                  </Layout>
                </ProtectedRoute>
              } />

              <Route path="/paraphraser" element={
                <ProtectedRoute>
                  <Layout>
                    <ErrorBoundary fallback={<RouteErrorFallback />}>
                      <Paraphraser />
                    </ErrorBoundary>
                  </Layout>
                </ProtectedRoute>
              } />

              <Route path="/grammar" element={
                <ProtectedRoute>
                  <Layout>
                    <ErrorBoundary fallback={<RouteErrorFallback />}>
                      <GrammarChecker />
                    </ErrorBoundary>
                  </Layout>
                </ProtectedRoute>
              } />

              <Route path="/humanizer" element={
                <ProtectedRoute>
                  <Layout>
                    <ErrorBoundary fallback={<RouteErrorFallback />}>
                      <Humanizer />
                    </ErrorBoundary>
                  </Layout>
                </ProtectedRoute>
              } />

              <Route path="/format-check" element={
                <ProtectedRoute>
                  <Layout>
                    <ErrorBoundary fallback={<RouteErrorFallback />}>
                      <FormatVerifier />
                    </ErrorBoundary>
                  </Layout>
                </ProtectedRoute>
              } />

              <Route path="/citations" element={
                <ProtectedRoute>
                  <Layout>
                    <ErrorBoundary fallback={<RouteErrorFallback />}>
                      <Citations />
                    </ErrorBoundary>
                  </Layout>
                </ProtectedRoute>
              } />

              <Route path="/research" element={
                <ProtectedRoute>
                  <Layout>
                    <ErrorBoundary fallback={<RouteErrorFallback />}>
                      <ResearchSearch />
                    </ErrorBoundary>
                  </Layout>
                </ProtectedRoute>
              } />

              <Route path="/writing" element={
                <ProtectedRoute>
                  <Layout>
                    <ErrorBoundary fallback={<RouteErrorFallback />}>
                      <WritingAnalysis />
                    </ErrorBoundary>
                  </Layout>
                </ProtectedRoute>
              } />

              <Route path="/compare" element={
                <ProtectedRoute>
                  <Layout>
                    <ErrorBoundary fallback={<RouteErrorFallback />}>
                      <DocumentCompare />
                    </ErrorBoundary>
                  </Layout>
                </ProtectedRoute>
              } />

              <Route path="/scan-history" element={
                <ProtectedRoute>
                  <Layout>
                    <ErrorBoundary fallback={<RouteErrorFallback />}>
                      <ScanHistory />
                    </ErrorBoundary>
                  </Layout>
                </ProtectedRoute>
              } />

              <Route path="*" element={<NotFound />} />
            </Routes>
          </Suspense>
          <Toaster
            position="top-right"
            toastOptions={{
              duration: 3500,
              style: {
                borderRadius: "12px",
                fontSize: "13px",
                fontWeight: "500",
                boxShadow: "0 8px 24px rgba(0,0,0,0.10)",
                border: "1px solid rgba(0,0,0,0.06)",
              },
              success: {
                iconTheme: { primary: "#10b981", secondary: "#fff" },
              },
              error: {
                iconTheme: { primary: "#8e4a4a", secondary: "#fff" },
              },
            }}
          />
        </BrowserRouter>
      </QueryClientProvider>
    </ErrorBoundary>
  );
}
