import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { motion, AnimatePresence } from "framer-motion";
import { Loader2, Mail, ShieldAlert, Key, ArrowLeft, Eye, EyeOff } from "lucide-react";
import api from "@/services/api";
import toast from "react-hot-toast";

export default function ForgotPassword() {
  const navigate = useNavigate();
  const [step, setStep] = useState<1 | 2 | 3>(1);

  const [email, setEmail] = useState("");
  const [token, setToken] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPass, setShowPass] = useState(false);

  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [loading, setLoading] = useState(false);

  const handleRequest = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!email) {
      setError("Email is required");
      return;
    }
    setError("");
    setLoading(true);
    try {
      const res = await api.post("/auth/send-reset/", { email });
      if (res.data.success) {
        setSuccess("Reset code sent to your email.");
        setStep(2);
      }
    } catch (err: any) {
      setError(err.response?.data?.error || "Failed to send reset code");
    } finally {
      setLoading(false);
    }
  };

  const handleVerify = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!token || token.length !== 6) {
      setError("Please enter a valid 6-digit code");
      return;
    }
    setError("");
    setLoading(true);
    try {
      const res = await api.post("/auth/verify-reset-code/", { email, token });
      if (res.data.success) {
        setSuccess("Code verified successfully.");
        setStep(3);
      }
    } catch (err: any) {
      setError(err.response?.data?.error || "Invalid reset code");
    } finally {
      setLoading(false);
    }
  };

  const handleComplete = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newPassword || !confirmPassword) {
      setError("Please fill in all fields");
      return;
    }
    if (newPassword !== confirmPassword) {
      setError("Passwords do not match");
      return;
    }
    if (newPassword.length < 8) {
      setError("Password must be at least 8 characters long");
      return;
    }
    setError("");
    setLoading(true);
    try {
      const res = await api.post("/auth/complete-reset/", {
        email,
        token,
        new_password: newPassword,
      });
      if (res.data.success) {
        toast.success("Password reset successful!");
        navigate("/login");
      }
    } catch (err: any) {
      setError(err.response?.data?.error || "Failed to reset password");
    } finally {
      setLoading(false);
    }
  };

  const slideVariants = {
    enter: { opacity: 0, x: 20 },
    center: { opacity: 1, x: 0, transition: { duration: 0.3 } },
    exit: { opacity: 0, x: -20, transition: { duration: 0.2 } },
  };

  /* ── Step progress indicator ── */
  const steps = ["Email", "Verify", "Password"];

  return (
    <div className="relative min-h-screen flex items-center justify-center bg-gradient-to-br from-[#0C0B0A] via-[#171613] to-[#0C0B0A] px-4 py-12">
      {/* Living-Manuscript atmosphere — aurora mesh + ink blots + drifting glyphs */}
      <div className="absolute inset-0 overflow-hidden pointer-events-none" aria-hidden="true">
        <div className="aurora absolute inset-0 opacity-70" />
        <div className="blot-slow absolute -top-24 -left-16 h-80 w-96 bg-gradient-to-br from-brand-500/25 to-brand-800/15" />
        <div className="blot absolute -bottom-24 right-0 h-72 w-80 bg-gradient-to-br from-accent-400/20 to-accent-700/10" />
        {/* Drifting manuscript glyphs */}
        <span className="drift absolute left-[14%] top-[22%] font-mono text-2xl text-white/10">§</span>
        <span className="drift-slow absolute right-[16%] top-[30%] font-mono text-lg text-accent-400/30">✦</span>
        <span className="drift absolute bottom-[26%] left-[22%] font-mono text-xl text-white/[0.08]">¶</span>
        <span className="drift-slow absolute bottom-[20%] right-[24%] font-mono text-base text-white/10">[1]</span>
        <span className="drift absolute top-[60%] left-[46%] font-mono text-lg text-white/[0.07]">”</span>
      </div>

      <motion.div
        initial={{ opacity: 0, y: 24 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5, ease: "easeOut" }}
        className="relative z-10 w-full max-w-md"
      >
        {/* Glass card */}
        <div className="glass-float rounded-2xl p-8">
          {/* Folio marker */}
          <div className="lens-in mb-6 flex items-center gap-3" style={{ animationDelay: "0.05s" }}>
            <span className="folio-num">01</span>
            <span className="scene-label">
              folio ii · <b>recovery</b>
            </span>
            <div className="hairline flex-1" />
          </div>

          {/* Logo */}
          <div className="lens-in flex items-center justify-center gap-3 mb-8" style={{ animationDelay: "0.1s" }}>
            <div className="w-12 h-12 rounded-2xl bg-gradient-to-br from-brand-400 to-brand-600 flex items-center justify-center shadow-[0_0_32px_rgba(201,169,106,0.35)]">
              <span className="text-xl font-extrabold text-white">A</span>
            </div>
            <span className="text-xl font-bold text-white tracking-tight">
              Academia
              <span className="grad-text">AI</span>
            </span>
          </div>

          {/* Step progress pills */}
          <div className="lens-in flex items-center justify-center gap-2 mb-7" style={{ animationDelay: "0.15s" }}>
            {steps.map((s, i) => (
              <div key={s} className="flex items-center gap-2">
                <div
                  className={`flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold transition-all duration-300 ${
                    step === i + 1
                      ? "bg-brand-500/25 border border-brand-400/40 text-brand-300"
                      : step > i + 1
                      ? "bg-accent-500/15 border border-accent-400/40 text-accent-300"
                      : "bg-white/5 border border-white/10 text-slate-500"
                  }`}
                >
                  <span
                    className={`w-4 h-4 rounded-full flex items-center justify-center text-[10px] font-bold ${
                      step > i + 1
                        ? "bg-accent-400 text-[#17120a]"
                        : step === i + 1
                        ? "bg-brand-500 text-white"
                        : "bg-white/10 text-slate-500"
                    }`}
                  >
                    {step > i + 1 ? "✓" : i + 1}
                  </span>
                  {s}
                </div>
                {i < steps.length - 1 && (
                  <div
                    className={`w-6 h-px transition-all duration-300 ${
                      step > i + 1 ? "bg-accent-400/60" : "bg-white/10"
                    }`}
                  />
                )}
              </div>
            ))}
          </div>

          {/* Error / success banners */}
          <AnimatePresence mode="wait">
            {error && (
              <motion.div
                key="error"
                initial={{ opacity: 0, y: -8 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -8 }}
                transition={{ duration: 0.2 }}
                className="mb-4 px-4 py-3 rounded-xl bg-red-500/10 border border-red-500/20 text-red-400 text-sm text-center"
              >
                {error}
              </motion.div>
            )}
            {success && !error && (
              <motion.div
                key="success"
                initial={{ opacity: 0, y: -8 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -8 }}
                transition={{ duration: 0.2 }}
                className="mb-4 px-4 py-3 rounded-xl bg-emerald-500/10 border border-emerald-500/20 text-emerald-400 text-sm text-center"
              >
                {success}
              </motion.div>
            )}
          </AnimatePresence>

          {/* ── Step panels ── */}
          <AnimatePresence mode="wait">
            {/* Step 1 — Email */}
            {step === 1 && (
              <motion.div key="step1" variants={slideVariants} initial="enter" animate="center" exit="exit">
                <h1 className="font-display tracking-tight text-2xl font-bold text-white text-center mb-1.5">Forgot Password?</h1>
                <p className="text-slate-400 text-sm text-center mb-7 leading-relaxed">
                  Enter your email and we'll send you a 6-digit verification code.
                </p>

                <form onSubmit={handleRequest} className="space-y-5">
                  <div className="lens-in" style={{ animationDelay: "0.2s" }}>
                    <label className="block text-sm font-medium text-slate-300 mb-2">Email Address</label>
                    <div className="relative">
                      <Mail className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4.5 h-4.5 text-slate-500 pointer-events-none" />
                      <input
                        type="email"
                        value={email}
                        onChange={(e) => setEmail(e.target.value)}
                        className="w-full pl-11 pr-4 py-3 rounded-xl border border-white/10 bg-white/5 text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-brand-500/40 focus:border-brand-500 transition-all text-sm"
                        placeholder="you@university.edu"
                        required
                      />
                    </div>
                  </div>

                  <div className="lens-in" style={{ animationDelay: "0.26s" }}>
                    <button
                      type="submit"
                      disabled={loading}
                      className="pill glare w-full justify-center disabled:opacity-50 disabled:cursor-not-allowed disabled:hover:translate-y-0 disabled:hover:shadow-none"
                    >
                      {loading ? <Loader2 className="w-5 h-5 animate-spin" /> : "Send Verification Code"}
                    </button>
                  </div>
                </form>
              </motion.div>
            )}

            {/* Step 2 — Verify code */}
            {step === 2 && (
              <motion.div key="step2" variants={slideVariants} initial="enter" animate="center" exit="exit">
                <h1 className="font-display tracking-tight text-2xl font-bold text-white text-center mb-1.5">Verify Code</h1>
                <p className="text-slate-400 text-sm text-center mb-7 leading-relaxed">
                  We've sent a 6-digit code to{" "}
                  <span className="text-brand-300 font-medium">{email}</span>. Enter it below.
                </p>

                <form onSubmit={handleVerify} className="space-y-5">
                  <div className="lens-in" style={{ animationDelay: "0.2s" }}>
                    <label className="block text-sm font-medium text-slate-300 mb-2">6-Digit Code</label>
                    <div className="relative">
                      <ShieldAlert className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4.5 h-4.5 text-slate-500 pointer-events-none" />
                      <input
                        type="text"
                        placeholder="123456"
                        maxLength={6}
                        value={token}
                        onChange={(e) => setToken(e.target.value.replace(/\D/g, ""))}
                        className="w-full pl-11 pr-4 py-3 rounded-xl border border-white/10 bg-white/5 text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-brand-500/40 focus:border-brand-500 transition-all text-center text-2xl tracking-[0.5em] font-mono"
                        required
                      />
                    </div>
                  </div>

                  <div className="lens-in" style={{ animationDelay: "0.26s" }}>
                    <button
                      type="submit"
                      disabled={loading}
                      className="pill glare w-full justify-center disabled:opacity-50 disabled:cursor-not-allowed disabled:hover:translate-y-0 disabled:hover:shadow-none"
                    >
                      {loading ? <Loader2 className="w-5 h-5 animate-spin" /> : "Verify Code"}
                    </button>
                  </div>
                </form>

                <button
                  onClick={() => { setStep(1); setToken(""); setError(""); setSuccess(""); }}
                  className="lens-in mt-4 w-full flex items-center justify-center gap-1.5 text-sm text-slate-400 hover:text-brand-300 transition-colors"
                  style={{ animationDelay: "0.32s" }}
                >
                  <ArrowLeft className="w-4 h-4" />
                  Use a different email
                </button>
              </motion.div>
            )}

            {/* Step 3 — New password */}
            {step === 3 && (
              <motion.div key="step3" variants={slideVariants} initial="enter" animate="center" exit="exit">
                <h1 className="font-display tracking-tight text-2xl font-bold text-white text-center mb-1.5">New Password</h1>
                <p className="text-slate-400 text-sm text-center mb-7 leading-relaxed">
                  Set a secure new password for your account.
                </p>

                <form onSubmit={handleComplete} className="space-y-5">
                  {/* New password */}
                  <div className="lens-in" style={{ animationDelay: "0.2s" }}>
                    <label className="block text-sm font-medium text-slate-300 mb-2">New Password</label>
                    <div className="relative">
                      <Key className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4.5 h-4.5 text-slate-500 pointer-events-none" />
                      <input
                        type={showPass ? "text" : "password"}
                        value={newPassword}
                        onChange={(e) => setNewPassword(e.target.value)}
                        className="w-full pl-11 pr-12 py-3 rounded-xl border border-white/10 bg-white/5 text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-brand-500/40 focus:border-brand-500 transition-all text-sm"
                        placeholder="Enter new password"
                        required
                        minLength={8}
                      />
                      <button
                        type="button"
                        onClick={() => setShowPass(!showPass)}
                        className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-brand-300 transition-colors"
                        aria-label={showPass ? "Hide password" : "Show password"}
                      >
                        {showPass ? <EyeOff className="w-5 h-5" /> : <Eye className="w-5 h-5" />}
                      </button>
                    </div>
                  </div>

                  {/* Confirm password */}
                  <div className="lens-in" style={{ animationDelay: "0.26s" }}>
                    <label className="block text-sm font-medium text-slate-300 mb-2">Confirm Password</label>
                    <div className="relative">
                      <Key className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4.5 h-4.5 text-slate-500 pointer-events-none" />
                      <input
                        type={showPass ? "text" : "password"}
                        value={confirmPassword}
                        onChange={(e) => setConfirmPassword(e.target.value)}
                        className="w-full pl-11 pr-4 py-3 rounded-xl border border-white/10 bg-white/5 text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-brand-500/40 focus:border-brand-500 transition-all text-sm"
                        placeholder="Confirm new password"
                        required
                        minLength={8}
                      />
                    </div>
                  </div>

                  <div className="lens-in" style={{ animationDelay: "0.32s" }}>
                    <button
                      type="submit"
                      disabled={loading}
                      className="pill glare w-full justify-center disabled:opacity-50 disabled:cursor-not-allowed disabled:hover:translate-y-0 disabled:hover:shadow-none"
                    >
                      {loading ? <Loader2 className="w-5 h-5 animate-spin" /> : "Reset Password"}
                    </button>
                  </div>
                </form>
              </motion.div>
            )}
          </AnimatePresence>

          {/* Back to sign in */}
          <p className="text-center text-sm text-slate-500 mt-8">
            Remember your password?{" "}
            <Link
              to="/login"
              className="text-brand-400 hover:text-brand-300 font-semibold transition-colors"
            >
              Sign in
            </Link>
          </p>
        </div>
      </motion.div>
    </div>
  );
}


