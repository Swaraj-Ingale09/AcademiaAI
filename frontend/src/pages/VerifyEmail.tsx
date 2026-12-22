import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { motion, AnimatePresence } from "framer-motion";
import { Loader2, CheckCircle, XCircle } from "lucide-react";
import api from "@/services/api";

export default function VerifyEmail() {
  const { token } = useParams<{ token: string }>();
  const [status, setStatus] = useState<"loading" | "success" | "error">("loading");
  const [errorMsg, setErrorMsg] = useState("");

  useEffect(() => {
    const verify = async () => {
      try {
        await api.post("/auth/verify-email/", { token });
        setStatus("success");
      } catch (err: any) {
        setStatus("error");
        setErrorMsg(
          err.response?.data?.detail || "Invalid or expired verification link."
        );
      }
    };
    if (token) verify();
  }, [token]);

  return (
    <div className="relative min-h-screen flex items-center justify-center bg-gradient-to-br from-[#0C0B0A] via-[#171613] to-[#0C0B0A] px-4">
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
        <div className="glass-float rounded-2xl p-8 text-center">
          {/* Folio marker */}
          <div className="lens-in mb-6 flex items-center gap-3" style={{ animationDelay: "0.05s" }}>
            <span className="folio-num">01</span>
            <span className="scene-label">
              folio ii · <b>verification</b>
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

          <AnimatePresence mode="wait">
            {/* Loading */}
            {status === "loading" && (
              <motion.div
                key="loading"
                initial={{ opacity: 0, scale: 0.95 }}
                animate={{ opacity: 1, scale: 1 }}
                exit={{ opacity: 0, scale: 0.95 }}
                transition={{ duration: 0.3 }}
                className="flex flex-col items-center gap-5 py-8"
              >
                <div className="relative w-16 h-16 flex items-center justify-center">
                  <div className="absolute inset-0 rounded-full bg-brand-500/10" />
                  <Loader2 className="w-9 h-9 text-brand-400 animate-spin relative z-10" />
                </div>
                <div>
                  <p className="font-display tracking-tight text-white font-semibold text-lg">
                    Verifying your email…
                  </p>
                  <p className="text-slate-400 text-sm mt-1">This will only take a moment.</p>
                </div>
              </motion.div>
            )}

            {/* Success */}
            {status === "success" && (
              <motion.div
                key="success"
                initial={{ opacity: 0, scale: 0.95 }}
                animate={{ opacity: 1, scale: 1 }}
                exit={{ opacity: 0, scale: 0.95 }}
                transition={{ duration: 0.35 }}
                className="flex flex-col items-center gap-5 py-8"
              >
                <motion.div
                  initial={{ scale: 0 }}
                  animate={{ scale: 1 }}
                  transition={{ type: "spring", stiffness: 260, damping: 20, delay: 0.1 }}
                  className="w-20 h-20 rounded-full bg-gradient-to-br from-accent-400/25 to-accent-500/10 border border-accent-400/40 flex items-center justify-center shadow-[0_0_40px_rgba(203,163,91,0.18)]"
                >
                  <CheckCircle className="w-11 h-11 text-accent-400" />
                </motion.div>
                <div>
                  <h2 className="font-display tracking-tight text-2xl font-bold text-white mb-1.5">
                    Email Verified!
                  </h2>
                  <p className="text-slate-400 text-sm leading-relaxed">
                    Your account has been activated successfully.<br />You can now sign in.
                  </p>
                </div>
                <div className="grad-rule h-px w-24 opacity-80" aria-hidden="true" />
                <Link
                  to="/login"
                  className="pill glare mt-1 inline-flex items-center justify-center"
                >
                  Sign In
                </Link>
              </motion.div>
            )}

            {/* Error */}
            {status === "error" && (
              <motion.div
                key="error"
                initial={{ opacity: 0, scale: 0.95 }}
                animate={{ opacity: 1, scale: 1 }}
                exit={{ opacity: 0, scale: 0.95 }}
                transition={{ duration: 0.35 }}
                className="flex flex-col items-center gap-5 py-8"
              >
                <motion.div
                  initial={{ scale: 0 }}
                  animate={{ scale: 1 }}
                  transition={{ type: "spring", stiffness: 260, damping: 20, delay: 0.1 }}
                  className="w-20 h-20 rounded-full bg-gradient-to-br from-red-500/20 to-red-500/5 border border-red-400/30 flex items-center justify-center shadow-[0_0_40px_rgba(239,68,68,0.12)]"
                >
                  <XCircle className="w-11 h-11 text-red-400" />
                </motion.div>
                <div>
                  <h2 className="font-display tracking-tight text-2xl font-bold text-white mb-1.5">
                    Verification Failed
                  </h2>
                  <p className="text-slate-400 text-sm leading-relaxed max-w-xs mx-auto">{errorMsg}</p>
                </div>
                <div className="grad-rule h-px w-24 opacity-80" aria-hidden="true" />
                <Link
                  to="/login"
                  className="pill glare mt-1 inline-flex items-center justify-center"
                >
                  Back to Sign In
                </Link>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </motion.div>
    </div>
  );
}


