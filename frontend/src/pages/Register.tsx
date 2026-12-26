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
  GraduationCap,
  FlaskConical,
  UserCheck,
  ScanSearch,
  ShieldCheck,
  Sparkles,
  BookOpen,
} from "lucide-react";

/* ─── Types ────────────────────────────────────────────────── */
type Role = "student" | "researcher" | "advisor";

interface FormState {
  email: string;
  username: string;
  password: string;
  password_confirm: string;
  university: string;
  role: Role;
}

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

/* ─── Role config ──────────────────────────────────────────── */
const ROLES: { id: Role; label: string; icon: typeof GraduationCap }[] = [
  { id: "student", label: "Student", icon: GraduationCap },
  { id: "researcher", label: "Researcher", icon: FlaskConical },
  { id: "advisor", label: "Advisor", icon: UserCheck },
];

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
export default function Register() {
  const { register } = useAuthStore();
  const navigate = useNavigate();

  const [form, setForm] = useState<FormState>({
    email: "",
    username: "",
    password: "",
    password_confirm: "",
    university: "",
    role: "student",
  });
  const [showPass, setShowPass] = useState(false);
  const [loading, setLoading] = useState(false);

  const update = (key: keyof FormState, value: string) =>
    setForm((prev) => ({ ...prev, [key]: value }));

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (form.password !== form.password_confirm) {
      toast.error("Passwords don't match");
      return;
    }
    setLoading(true);
    try {
      const result = await register(form);
      const token = result.verification_url?.split("/verify-email/")[1];
      if (token) {
        // DEBUG backend handed us the link directly (console email backend
        // never delivers mail) — complete verification immediately.
        toast.success("Account created! Verifying your email…");
        navigate(`/verify-email/${token}`);
      } else {
        toast.success("Account created! Check your email to verify your account.");
        navigate("/verify-email-required");
      }
    } catch (err: any) {
      const data = err.response?.data;
      const msg =
        data?.message ||
        data?.detail ||
        data?.password_confirm?.[0] ||
        data?.email?.[0] ||
        data?.username?.[0] ||
        data?.password?.[0] ||
        "Registration failed";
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
          {/* Edge fades */}
          <div className="absolute top-0 inset-x-0 h-32 bg-gradient-to-b from-[#121629]/60 to-transparent" />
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
          <span className="badge-brand ml-1 text-[10px]">Free</span>
        </motion.div>

        {/* Headline */}
        <div className="relative z-10 flex flex-col gap-8 my-auto py-10">
          <motion.div {...fadeUp(0.1)}>
            <p className="text-[11px] font-semibold uppercase tracking-[0.15em] text-brand-400/80 mb-3">
              No credit card required
            </p>
            <h1 className="display text-[2.1rem] xl:text-[2.4rem] text-white leading-[1.18] mb-4">
              Join the Future of
              <br />
              <span className="grad-text">Academic Writing</span>
            </h1>
            <p className="text-[13.5px] text-slate-400 leading-relaxed max-w-[340px]">
              Start using AcademiaAI for free. Access powerful tools built for
              students, researchers, and academic advisors.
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
          RIGHT PANEL — Register Form
          ══════════════════════════════════ */}
      <div className="flex-1 flex items-center justify-center px-5 py-10 overflow-y-auto">
        <motion.div
          {...fadeUp(0.05)}
          className="w-full max-w-[420px]"
        >
          {/* Mobile-only logo */}
          <div
            className="lens-in lg:hidden flex items-center gap-2.5 mb-7"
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
          <div className="lens-in mb-6" style={{ animationDelay: "0.12s" }}>
            <div className="mb-4 flex items-center gap-3">
              <span className="folio-num">01</span>
              <span className="scene-label">
                chapter i · <b>enrolment</b>
              </span>
              <div className="hairline flex-1" />
            </div>
            <h2 className="font-display tracking-tight text-[22px] font-bold text-slate-900 dark:text-white mb-1">
              Create your account
            </h2>
            <p className="text-sm text-slate-500 dark:text-slate-400">
              Free forever. No credit card needed.
            </p>
          </div>

          {/* Form */}
          <form onSubmit={handleSubmit} className="space-y-4" noValidate>
            {/* Username + Email row */}
            <div className="lens-in grid grid-cols-2 gap-3" style={{ animationDelay: "0.2s" }}>
              <div>
                <label htmlFor="reg-username" className="label">
                  Username
                </label>
                <input
                  id="reg-username"
                  type="text"
                  autoComplete="username"
                  value={form.username}
                  onChange={(e) => update("username", e.target.value)}
                  className="input-field focus:ring-brand-500/40 focus:border-brand-500"
                  placeholder="johndoe"
                  required
                />
              </div>
              <div>
                <label htmlFor="reg-email" className="label">
                  Email
                </label>
                <input
                  id="reg-email"
                  type="email"
                  autoComplete="email"
                  value={form.email}
                  onChange={(e) => update("email", e.target.value)}
                  className="input-field focus:ring-brand-500/40 focus:border-brand-500"
                  placeholder="you@uni.edu"
                  required
                />
              </div>
            </div>

            {/* University */}
            <div className="lens-in" style={{ animationDelay: "0.24s" }}>
              <label htmlFor="reg-university" className="label">
                University{" "}
                <span className="text-slate-400 font-normal">(optional)</span>
              </label>
              <input
                id="reg-university"
                type="text"
                value={form.university}
                onChange={(e) => update("university", e.target.value)}
                className="input-field focus:ring-brand-500/40 focus:border-brand-500"
                placeholder="e.g. MIT, Harvard, Oxford"
              />
            </div>

            {/* Role selector */}
            <div className="lens-in" style={{ animationDelay: "0.28s" }}>
              <label className="label">I am a</label>
              <div className="grid grid-cols-3 gap-2">
                {ROLES.map(({ id, label, icon: Icon }) => {
                  const active = form.role === id;
                  return (
                    <button
                      key={id}
                      type="button"
                      onClick={() => update("role", id)}
                      className={[
                        "relative glare flex flex-col items-center gap-1.5 px-2 py-3 rounded-xl text-xs font-medium border transition duration-150",
                        active
                          ? "bg-brand-500 text-white border-transparent shadow-md shadow-brand-500/25"
                          : "border-slate-200 text-slate-600 hover:border-brand-400 hover:bg-brand-50 dark:border-white/10 dark:text-slate-400 dark:hover:border-brand-400/40 dark:hover:bg-white/[0.04]",
                      ].join(" ")}
                    >
                      <Icon className={`h-4 w-4 ${active ? "text-white" : "text-slate-500 dark:text-slate-500"}`} />
                      {label}
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Password */}
            <div className="lens-in" style={{ animationDelay: "0.32s" }}>
              <label htmlFor="reg-password" className="label">
                Password
              </label>
              <div className="relative">
                <input
                  id="reg-password"
                  type={showPass ? "text" : "password"}
                  autoComplete="new-password"
                  value={form.password}
                  onChange={(e) => update("password", e.target.value)}
                  className="input-field pr-10 focus:ring-brand-500/40 focus:border-brand-500"
                  placeholder="Min. 8 characters"
                  required
                  minLength={8}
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

            {/* Confirm Password */}
            <div className="lens-in" style={{ animationDelay: "0.36s" }}>
              <label htmlFor="reg-password-confirm" className="label">
                Confirm Password
              </label>
              <input
                id="reg-password-confirm"
                type="password"
                autoComplete="new-password"
                value={form.password_confirm}
                onChange={(e) => update("password_confirm", e.target.value)}
                className="input-field focus:ring-brand-500/40 focus:border-brand-500"
                placeholder="Repeat your password"
                required
                minLength={8}
              />
              {/* Inline mismatch hint */}
              {form.password_confirm.length > 0 &&
                form.password !== form.password_confirm && (
                  <p className="field-error mt-1.5">Passwords don&apos;t match</p>
                )}
            </div>

            {/* Submit */}
            <div className="lens-in pt-1" style={{ animationDelay: "0.4s" }}>
              <button
                type="submit"
                disabled={loading}
                className="pill glare w-full justify-center py-3 disabled:opacity-50 disabled:cursor-not-allowed disabled:hover:translate-y-0 disabled:hover:shadow-none"
              >
                {loading ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  "Create Account"
                )}
              </button>
            </div>
          </form>

          {/* ToS note */}
          <p className="lens-in text-[11px] text-center text-slate-400 dark:text-slate-500 mt-3 leading-relaxed" style={{ animationDelay: "0.44s" }}>
            By creating an account, you agree to our{" "}
            <Link
              to="/terms"
              className="underline underline-offset-2 text-brand-600 hover:text-brand-700 dark:text-brand-400 dark:hover:text-brand-300 transition-colors"
            >
              Terms
            </Link>{" "}
            and{" "}
            <Link
              to="/privacy"
              className="underline underline-offset-2 text-brand-600 hover:text-brand-700 dark:text-brand-400 dark:hover:text-brand-300 transition-colors"
            >
              Privacy Policy
            </Link>
            .
          </p>

          {/* Divider */}
          <div
            className="lens-in my-5 flex items-center gap-3"
            style={{ animationDelay: "0.46s" }}
          >
            <div className="hairline flex-1" />
            <span className="scene-label">
              already <b>enrolled</b>?
            </span>
            <div className="hairline flex-1" />
          </div>

          {/* Login link */}
          <p
            className="lens-in text-center text-[13px] text-slate-500 dark:text-slate-400"
            style={{ animationDelay: "0.48s" }}
          >
            Already registered?{" "}
            <Link
              to="/login"
              className="font-semibold text-brand-600 hover:text-brand-700 dark:text-brand-400 dark:hover:text-brand-300 transition-colors"
            >
              Sign in instead →
            </Link>
          </p>
        </motion.div>
      </div>
    </div>
  );
}
