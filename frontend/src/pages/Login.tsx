import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuthStore } from "@/stores/authStore";
import { motion } from "framer-motion";
import toast from "react-hot-toast";
import {
  Eye,
  EyeOff,
  Loader2,
  Zap,
  ShieldCheck,
  ScanSearch,
  Sparkles,
  BookOpen,
} from "lucide-react";

/* ─── Left-panel feature data ─────────────────────────────── */
const FEATURES = [
  {
    icon: ScanSearch,
    label: "Plagiarism Detection",
    desc: "Scan against 90M+ academic sources instantly",
  },
  {
    icon: ShieldCheck,
    label: "AI Content Detection",
    desc: "20+ metric ML analysis with confidence scores",
  },
  {
    icon: Sparkles,
    label: "Smart Paraphraser",
    desc: "Multiple rewriting modes powered by LLMs",
  },
  {
    icon: BookOpen,
    label: "AI Humanizer",
    desc: "Transform AI-generated text naturally",
  },
] as const;

const STATS = [
  { value: "50K+", label: "Users" },
  { value: "2M+", label: "Scans" },
  { value: "99.9%", label: "Uptime" },
] as const;

/* ─── Animation variants ───────────────────────────────────── */
const fadeUp = (delay = 0) => ({
  initial: { opacity: 0, y: 18 },
  animate: { opacity: 1, y: 0 },
  transition: { duration: 0.5, delay, ease: [0.22, 1, 0.36, 1] },
});

const slideIn = (delay = 0) => ({
  initial: { opacity: 0, x: -20 },
  animate: { opacity: 1, x: 0 },
  transition: { duration: 0.45, delay, ease: [0.22, 1, 0.36, 1] },
});

/* ─── Component ────────────────────────────────────────────── */
export default function Login() {
  const { login } = useAuthStore();
  const navigate = useNavigate();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPass, setShowPass] = useState(false);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      await login(email, password);
      // Unverified accounts keep full access to the personal workspace
      // (quota, history, activity all work) — the dashboard carries a
      // verification banner instead. The hard gate stays where a blocked
      // feature actually 403s (see api.ts → /verify-email-required).
      const profile = useAuthStore.getState().user;
      if (profile?.email_verified === false) {
        toast("Please verify your email to unlock all features", { icon: "📧" });
      } else {
        toast.success("Welcome back!");
      }
      navigate("/dashboard");
    } catch (err: any) {
      const data = err.response?.data;
      const msg =
        data?.message || data?.detail || data?.error || "Invalid credentials";
      toast.error(msg);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex bg-[#f3efe8] dark:bg-[#0b0e18]">
      {/* ══════════════════════════════════
          LEFT PANEL
          ══════════════════════════════════ */}
      <div className="ink-chapter auth-panel-left flex-col justify-between py-12 px-10 xl:px-14" style={{ background: "linear-gradient(160deg, #121629 0%, #0e1120 50%, #0b0e18 100%)" }}>
        {/* Living-Manuscript atmosphere — aurora mesh + ink blots + drifting glyphs */}
        <div aria-hidden className="pointer-events-none absolute inset-0 overflow-hidden">
          <div className="aurora absolute inset-0 opacity-70" />
          <div className="blot-slow absolute -top-20 -left-16 h-72 w-80 bg-gradient-to-br from-brand-500/30 to-brand-800/15" />
          <div className="blot absolute bottom-6 right-0 h-56 w-64 bg-gradient-to-br from-accent-400/25 to-accent-700/10" />
          {/* Drifting manuscript glyphs */}
          <span className="drift absolute right-[13%] top-[19%] font-mono text-2xl text-white/10">§</span>
          <span className="drift-slow absolute left-[11%] top-[42%] font-mono text-lg text-accent-400/30">✦</span>
          <span className="drift absolute bottom-[30%] right-[24%] font-mono text-xl text-white/[0.08]">¶</span>
          <span className="drift-slow absolute bottom-[16%] left-[24%] font-mono text-base text-white/10">[1]</span>
          {/* Subtle grid */}
          <div className="absolute inset-0 bg-[linear-gradient(rgba(255,255,255,0.025)_1px,transparent_1px),linear-gradient(90deg,rgba(255,255,255,0.025)_1px,transparent_1px)] bg-[size:56px_56px]" />
          {/* Top-edge fade */}
          <div className="absolute top-0 inset-x-0 h-32 bg-gradient-to-b from-[#121629]/60 to-transparent" />
          {/* Bottom-edge fade */}
          <div className="absolute bottom-0 inset-x-0 h-32 bg-gradient-to-t from-[#0b0e18]/80 to-transparent" />
        </div>

        {/* Logo */}
        <motion.div {...fadeUp(0)} className="lens-in relative z-10 flex items-center gap-2.5" style={{ animationDelay: "0.05s" }}>
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-600 shadow-lg shadow-brand-600/40">
            <Zap className="h-[18px] w-[18px] text-white" strokeWidth={2.5} />
          </div>
          <span className="text-[17px] font-semibold text-white tracking-tight">
            Academia
            <span className="bg-gradient-to-r from-brand-300 to-accent-400 bg-clip-text text-transparent">
              AI
            </span>
          </span>
          <span className="badge-brand ml-1 text-[10px]">Beta</span>
        </motion.div>

        {/* Headline */}
        <div className="relative z-10 flex flex-col gap-8 my-auto py-10">
          <motion.div {...fadeUp(0.1)}>
            <p className="text-[11px] font-semibold uppercase tracking-[0.15em] text-brand-400/80 mb-3">
              Trusted by 50,000+ researchers
            </p>
            <h1 className="display text-[2.1rem] xl:text-[2.4rem] text-white leading-[1.18] mb-4">
              Your AI-Powered
              <br />
              <span className="grad-text">Academic Toolkit</span>
            </h1>
            <p className="text-[13.5px] text-slate-400 leading-relaxed max-w-[340px]">
              Plagiarism detection, AI content analysis, paraphrasing, and
              citation management — all in one seamless platform.
            </p>
          </motion.div>

          {/* Feature rows */}
          <div className="space-y-2.5">
            {FEATURES.map((feat, i) => (
              <motion.div
                key={feat.label}
                {...slideIn(0.2 + i * 0.07)}
                className="group glare flex items-center gap-3.5 p-3.5 rounded-xl bg-white/[0.04] border border-white/[0.07] hover:bg-white/[0.07] hover:border-brand-400/30 transition duration-200"
              >
                {/* Dot indicator */}
                <div className="relative flex-shrink-0">
                  <div className="gold-dot h-2 w-2 rounded-full" />
                  <div className="absolute inset-0 h-2 w-2 rounded-full bg-accent-400 animate-ping opacity-30" />
                </div>
                <div className="min-w-0">
                  <p className="text-[13px] font-semibold text-white leading-none mb-0.5">
                    {feat.label}
                  </p>
                  <p className="text-[11.5px] text-slate-500 leading-snug">
                    {feat.desc}
                  </p>
                </div>
                <feat.icon className="ml-auto flex-shrink-0 h-4 w-4 text-slate-600 group-hover:text-accent-400 transition-colors duration-200" />
              </motion.div>
            ))}
          </div>
        </div>

        {/* Stats */}
        <motion.div
          {...fadeUp(0.55)}
          className="relative z-10 flex items-center gap-6 pt-4"
        >
          <div className="grad-rule absolute inset-x-0 top-0 h-px opacity-70" />
          {STATS.map((stat, i) => (
            <div key={stat.label} className={i !== 0 ? "pl-6 border-l border-white/[0.07]" : ""}>
              <div className="text-[18px] font-bold text-white tabular-nums">
                {stat.value}
              </div>
              <div className="scene-label mt-0.5">{stat.label}</div>
            </div>
          ))}
        </motion.div>
      </div>

      {/* ══════════════════════════════════
          RIGHT PANEL — Login Form
          ══════════════════════════════════ */}
      <div className="flex-1 flex items-center justify-center px-5 py-14 overflow-y-auto">
        <motion.div
          {...fadeUp(0.05)}
          className="w-full max-w-[400px]"
        >
          {/* Mobile-only logo */}
          <div
            className="lens-in lg:hidden flex items-center gap-2.5 mb-8"
            style={{ animationDelay: "0.05s" }}
          >
            <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-brand-600">
              <Zap className="h-4 w-4 text-white" strokeWidth={2.5} />
            </div>
            <span className="text-[16px] font-semibold text-slate-900 dark:text-white tracking-tight">
              Academia
              <span className="grad-text">AI</span>
            </span>
          </div>

          {/* Heading + folio marker */}
          <div className="lens-in mb-7" style={{ animationDelay: "0.12s" }}>
            <div className="mb-4 flex items-center gap-3">
              <span className="folio-num">01</span>
              <span className="scene-label">
                chapter i · <b>access</b>
              </span>
              <div className="hairline flex-1" />
            </div>
            <h2 className="font-display tracking-tight text-[22px] font-bold text-slate-900 dark:text-white mb-1">
              Welcome back
            </h2>
            <p className="text-sm text-slate-500 dark:text-slate-400">
              Sign in to continue to your account.
            </p>
          </div>

          {/* Form */}
          <form onSubmit={handleSubmit} className="space-y-4" noValidate>
            {/* Email */}
            <div className="lens-in" style={{ animationDelay: "0.2s" }}>
              <label htmlFor="login-email" className="label">
                Email address
              </label>
              <input
                id="login-email"
                type="email"
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="input-field focus:ring-brand-500/40 focus:border-brand-500"
                placeholder="you@university.edu"
                required
              />
            </div>

            {/* Password */}
            <div className="lens-in" style={{ animationDelay: "0.26s" }}>
              <div className="flex items-center justify-between mb-1.5">
                <label htmlFor="login-password" className="label mb-0">
                  Password
                </label>
                <Link
                  to="/forgot-password"
                  className="text-[11.5px] font-medium text-brand-600 hover:text-brand-700 dark:text-brand-400 dark:hover:text-brand-300 transition-colors"
                >
                  Forgot password?
                </Link>
              </div>
              <div className="relative">
                <input
                  id="login-password"
                  type={showPass ? "text" : "password"}
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="input-field pr-10 focus:ring-brand-500/40 focus:border-brand-500"
                  placeholder="Enter your password"
                  required
                />
                <button
                  type="button"
                  onClick={() => setShowPass((v) => !v)}
                  aria-label={showPass ? "Hide password" : "Show password"}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-500 dark:text-slate-400 hover:text-brand-600 dark:hover:text-brand-300 transition-colors"
                >
                  {showPass ? (
                    <EyeOff className="h-4 w-4" />
                  ) : (
                    <Eye className="h-4 w-4" />
                  )}
                </button>
              </div>
            </div>

            {/* Submit */}
            <div className="lens-in pt-1" style={{ animationDelay: "0.32s" }}>
              <button
                type="submit"
                disabled={loading}
                className="pill glare w-full justify-center py-3 disabled:opacity-50 disabled:cursor-not-allowed disabled:hover:translate-y-0 disabled:hover:shadow-none"
              >
                {loading ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  "Sign In"
                )}
              </button>
            </div>
          </form>

          {/* Divider */}
          <div
            className="lens-in my-6 flex items-center gap-3"
            style={{ animationDelay: "0.38s" }}
          >
            <div className="hairline flex-1" />
            <span className="scene-label">
              new to <b>academiaai</b>?
            </span>
            <div className="hairline flex-1" />
          </div>

          {/* Register link */}
          <p
            className="lens-in text-center text-[13px] text-slate-500 dark:text-slate-400"
            style={{ animationDelay: "0.42s" }}
          >
            Don&apos;t have an account?{" "}
            <Link
              to="/register"
              className="font-semibold text-brand-600 hover:text-brand-700 dark:text-brand-400 dark:hover:text-brand-300 transition-colors"
            >
              Create one free →
            </Link>
          </p>

          {/* Trust badges */}
          <div
            className="lens-in mt-8 flex items-center justify-center gap-3 flex-wrap"
            style={{ animationDelay: "0.45s" }}
          >
            {["SOC 2 Compliant", "256-bit SSL", "GDPR Ready"].map((b) => (
              <span key={b} className="badge-brand text-[10px] py-1">
                {b}
              </span>
            ))}
          </div>
        </motion.div>
      </div>
    </div>
  );
}
