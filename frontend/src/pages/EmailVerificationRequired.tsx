import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import toast from "react-hot-toast";
import { Loader2, MailCheck, Send, ShieldAlert, LogOut, Sparkles } from "lucide-react";
import api from "@/services/api";
import { useAuthStore } from "@/stores/authStore";

/**
 * Shown whenever a feature returns 403 "Please verify your email…".
 * Gives the user a real way out: resend the link (and, when the backend
 * runs in DEBUG, follow the link directly since no mail server delivers it).
 */
export default function EmailVerificationRequired() {
  const { user, logout } = useAuthStore();
  const navigate = useNavigate();

  const [email, setEmail] = useState(user?.email || "");
  const [sending, setSending] = useState(false);
  const [sent, setSent] = useState(false);
  const [devUrl, setDevUrl] = useState<string | null>(null);

  // Already verified (e.g. verified in another tab) — nothing to do here.
  useEffect(() => {
    if (user?.email_verified) navigate("/dashboard", { replace: true });
  }, [user, navigate]);

  const handleResend = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!email.trim()) {
      toast.error("Enter your email address");
      return;
    }
    setSending(true);
    try {
      const { data } = await api.post("/auth/send-verification/", { email: email.trim() });
      setSent(true);
      const token = data.verification_url?.split("/verify-email/")[1];
      if (token) {
        setDevUrl(data.verification_url);
        toast.success("Verification link ready (dev mode)");
      } else {
        toast.success(data.message || "Verification link sent");
      }
    } catch (err: any) {
      toast.error(err.response?.data?.error || "Could not send verification email");
    } finally {
      setSending(false);
    }
  };

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  return (
    <div className="ink-chapter relative min-h-screen flex items-center justify-center bg-gradient-to-br from-[#0b0e18] via-[#121629] to-[#0b0e18] px-4 py-12">
      {/* Atmosphere */}
      <div className="absolute inset-0 overflow-hidden" aria-hidden="true">
        <div className="aurora absolute inset-0 opacity-70" />
        <div className="blot absolute -top-24 -left-16 h-80 w-96 bg-gradient-to-br from-brand-500/25 to-brand-800/15" />
        <div className="blot-slow absolute -bottom-24 right-0 h-72 w-80 bg-gradient-to-br from-accent-400/20 to-accent-700/10" />
        <span className="drift absolute left-[14%] top-[22%] font-mono text-2xl text-white/10">§</span>
        <span className="drift-slow absolute right-[16%] top-[30%] font-mono text-xl text-white/10">✦</span>
      </div>

      <motion.div
        initial={{ opacity: 0, y: 24 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5, ease: "easeOut" }}
        className="relative z-10 w-full max-w-md"
      >
        <div className="glass-float rounded-2xl p-8">
          {/* Folio marker */}
          <div className="lens-in mb-6 flex items-center gap-3" style={{ animationDelay: "0.05s" }}>
            <span className="folio-num">01</span>
            <span className="scene-label">
              folio ii · <b>verification required</b>
            </span>
            <div className="hairline flex-1" />
          </div>

          {/* Icon + heading */}
          <div className="lens-in flex items-center justify-center mb-5" style={{ animationDelay: "0.1s" }}>
            <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-brand-400/25 to-brand-600/10 border border-brand-400/40 flex items-center justify-center shadow-[0_0_32px_rgba(125,101,68,0.25)]">
              <ShieldAlert className="w-9 h-9 text-brand-400" />
            </div>
          </div>

          <div className="lens-in text-center mb-6" style={{ animationDelay: "0.15s" }}>
            <h1 className="display text-2xl font-bold text-white mb-2">
              Verify your email
            </h1>
            <p className="text-slate-400 text-sm leading-relaxed">
              All AI features — scans, paraphrasing, grammar checks, citations —
              are locked until your email address is verified. It takes one click.
            </p>
            {user && (
              <p className="text-slate-500 text-xs mt-2">
                Signed in as <b className="text-slate-300">{user.email}</b>
              </p>
            )}
          </div>

          {/* Resend form */}
          <form onSubmit={handleResend} className="lens-in space-y-3" style={{ animationDelay: "0.2s" }}>
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@uni.edu"
              aria-label="Email address"
              className="input-field w-full focus:ring-brand-500/40 focus:border-brand-500"
              required
            />
            <button
              type="submit"
              disabled={sending}
              className="pill glare w-full justify-center py-3 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {sending ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <>
                  <Send className="w-4 h-4 mr-2" />
                  {sent ? "Resend verification link" : "Send verification link"}
                </>
              )}
            </button>
          </form>

          {/* Dev-mode direct link (DEBUG backend only) */}
          {devUrl && (
            <motion.div
              initial={{ opacity: 0, height: 0 }}
              animate={{ opacity: 1, height: "auto" }}
              className="lens-in mt-4 rounded-xl border border-accent-400/30 bg-accent-400/10 p-4"
            >
              <p className="text-xs text-accent-300 flex items-center gap-1.5 mb-2">
                <Sparkles className="w-3.5 h-3.5" />
                Dev mode — no mail server is running, so verify instantly:
              </p>
              <button
                type="button"
                onClick={() => {
                  const token = devUrl.split("/verify-email/")[1];
                  if (token) navigate(`/verify-email/${token}`);
                }}
                className="pill glare w-full justify-center py-2.5 text-sm"
              >
                Verify my email now
              </button>
            </motion.div>
          )}

          {/* Sent confirmation */}
          {sent && !devUrl && (
            <motion.p
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              className="lens-in mt-4 text-xs text-slate-400 text-center leading-relaxed"
            >
              If an account exists for that address, a verification link is on
              its way. Check your inbox (and spam folder).
            </motion.p>
          )}

          {/* Footer actions */}
          <div className="lens-in mt-6 flex items-center justify-between text-xs" style={{ animationDelay: "0.3s" }}>
            <Link
              to="/dashboard"
              className="text-slate-400 hover:text-slate-200 transition-colors"
            >
              ← Back to dashboard
            </Link>
            <button
              type="button"
              onClick={handleLogout}
              className="flex items-center gap-1 text-slate-400 hover:text-red-400 transition-colors"
            >
              <LogOut className="w-3.5 h-3.5" /> Sign out
            </button>
          </div>

          <div className="lens-in mt-4 pt-4 border-t border-white/[0.07] flex items-center justify-center gap-1.5 text-[11px] text-slate-500" style={{ animationDelay: "0.35s" }}>
            <MailCheck className="w-3.5 h-3.5" />
            Verified users get full access to every AI feature.
          </div>
        </div>
      </motion.div>
    </div>
  );
}
