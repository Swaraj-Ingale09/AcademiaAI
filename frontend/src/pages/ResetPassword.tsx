import { useEffect } from "react";
import { Link, useNavigate } from "react-router-dom";
import { motion } from "framer-motion";

export default function ResetPassword() {
  const navigate = useNavigate();

  useEffect(() => {
    navigate("/forgot-password", { replace: true });
  }, [navigate]);

  return (
    <div className="ink-chapter relative min-h-screen flex items-center justify-center bg-gradient-to-br from-[#0b0e18] via-[#121629] to-[#0b0e18] px-4">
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
              folio ii · <b>redirect</b>
            </span>
            <div className="hairline flex-1" />
          </div>

          {/* Logo */}
          <div className="lens-in flex items-center justify-center gap-3 mb-8" style={{ animationDelay: "0.1s" }}>
            <div className="w-12 h-12 rounded-2xl bg-gradient-to-br from-brand-400 to-brand-600 flex items-center justify-center shadow-[0_0_32px_rgba(125,101,68,0.35)]">
              <span className="text-xl font-extrabold text-white">A</span>
            </div>
            <span className="text-xl font-bold text-white tracking-tight">
              Academia
              <span className="grad-text">AI</span>
            </span>
          </div>

          {/* Redirecting message */}
          <div className="lens-in flex flex-col items-center gap-4 py-4" style={{ animationDelay: "0.2s" }}>
            <div className="w-12 h-12 rounded-full border-2 border-brand-500/30 border-t-brand-400 animate-spin" />
            <p className="text-slate-400 text-sm">Redirecting to password reset…</p>
          </div>

          <Link
            to="/forgot-password"
            className="lens-in pill glare mt-4 inline-flex items-center justify-center disabled:opacity-50"
            style={{ animationDelay: "0.3s" }}
          >
            Go to Password Reset
          </Link>
        </div>
      </motion.div>
    </div>
  );
}
