import { useEffect, lazy, Suspense } from "react";
import { BrowserRouter, Routes, Route, Navigate, useNavigate } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AlertTriangle, RefreshCw } from "lucide-react";
import { useAuthStore } from "@/stores/authStore";
import { useThemeStore } from "@/stores/themeStore";
import { Layout, Panel, Button, Toast } from "@/ui";
import ErrorBoundary from "@/components/ErrorBoundary";
import NotFound from "@/pages/NotFound";

const Landing = lazy(() => import("@/pages/Landing"));
const KitPage = lazy(() => import("@/pages/KitPage"));
const Login = lazy(() => import("@/pages/Login"));
const Register = lazy(() => import("@/pages/Register"));
const VerifyEmail = lazy(() => import("@/pages/VerifyEmail"));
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
    <div className="flex h-screen items-center justify-center bg-canvas">
      <div className="flex flex-col items-center gap-md">
        {/* Brand mark — a sheet crossed by a proof line */}
        <div className="flex h-14 w-14 items-center justify-center rounded-lg border border-hairline bg-surface">
          <svg width="22" height="22" viewBox="0 0 24 24" fill="none" aria-hidden="true">
            <rect x="5" y="3" width="14" height="18" rx="1.5" stroke="var(--text)" strokeWidth="1.8" />
            <path d="M8 8h8M8 11.5h8M8 15h5" stroke="var(--muted)" strokeWidth="1.4" strokeLinecap="round" />
            <path d="M2.5 12h19" stroke="var(--proof)" strokeWidth="1.8" strokeLinecap="round" />
          </svg>
        </div>
        <div className="h-px w-40 overflow-hidden bg-hairline">
          <div className="h-full w-1/3 animate-scan bg-[var(--proof-text)]" />
        </div>
        <p className="font-mono text-mono uppercase tracking-[0.2em] text-muted">Loading</p>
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
    <div className="flex items-center justify-center px-4 py-xl">
      <Panel className="max-w-sm w-full text-center">
        <div className="mx-auto mb-md flex h-11 w-11 items-center justify-center rounded-md bg-raised text-flag" aria-hidden="true">
          <AlertTriangle className="h-5 w-5" />
        </div>

        <h2 className="font-display text-title text-ink">Page error</h2>
        <p className="mb-lg mt-xs text-body-sm leading-relaxed text-muted">
          This page ran into a problem. You can try again or go back to the
          dashboard.
        </p>

        <div className="flex items-center justify-center gap-xs">
          <Button
            onClick={() => window.location.reload()}
            aria-label="Reload page to try again"
          >
            <RefreshCw className="h-4 w-4" aria-hidden="true" />
            Try again
          </Button>
          <Button
            variant="secondary"
            onClick={() => navigate("/dashboard")}
            aria-label="Go to Dashboard"
          >
            Dashboard
          </Button>
        </div>
      </Panel>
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
  const { fetchProfile } = useAuthStore();
  const { theme } = useThemeStore();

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
          {/* Keyboard users can bypass the film entirely. */}
          <a href="#main-content" className="skip">
            Skip to content
          </a>

          <Suspense fallback={<PageLoader />}>
            <Routes>
              {/* ── Public routes (no per-route boundary needed) ── */}
              <Route path="/" element={<Landing />} />
              <Route path="/login" element={<PublicRoute><Login /></PublicRoute>} />
              <Route path="/register" element={<PublicRoute><Register /></PublicRoute>} />
              <Route path="/verify-email/:token" element={<VerifyEmail />} />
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

              <Route path="/__kit" element={<KitPage />} />

              <Route path="*" element={<NotFound />} />
            </Routes>
          </Suspense>
          <Toast />
        </BrowserRouter>
      </QueryClientProvider>
    </ErrorBoundary>
  );
}




