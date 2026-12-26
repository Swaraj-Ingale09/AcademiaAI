import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import { ArrowLeft, Home } from "lucide-react";

export default function NotFound() {
  return (
    <div className="min-h-screen relative flex items-center justify-center bg-surface-50 dark:bg-[#0b0e18] px-4 overflow-hidden">
      {/* Decorative background — aurora mesh + morphing ink blots */}
      <div className="absolute inset-0 pointer-events-none" aria-hidden="true">
        <div className="aurora absolute inset-0 opacity-70" />
        <div className="blot-slow absolute -top-24 -left-24 w-96 h-96 bg-gradient-to-br from-[#7d6544] to-[#55462f] opacity-25 dark:opacity-40 shadow-[0_24px_60px_rgba(125,101,68,0.3)]" />
        <div className="blot absolute top-1/2 -right-32 w-80 h-80 bg-gradient-to-br from-[#907a56] to-[#7d6544] opacity-20 dark:opacity-30 shadow-[0_24px_60px_rgba(125,101,68,0.28)]" />
        <div className="blot-slow absolute -bottom-20 left-1/3 w-72 h-72 bg-gradient-to-br from-[#c97b5a] to-[#8f5638] opacity-20 dark:opacity-30 shadow-[0_20px_50px_rgba(201,123,90,0.3)]" />
      </div>

      <motion.div
        initial={{ opacity: 0, y: 24 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5, ease: "easeOut" }}
        className="relative z-10 text-center max-w-lg w-full"
      >
        {/* Folio marker row */}
        <div className="flex items-center gap-4 mb-6 lens-in">
          <span className="folio-num">404</span>
          <span className="scene-label">
            interlude · <b>lost folio</b>
          </span>
          <div className="hairline flex-1" />
        </div>

        {/* 404 number */}
        <motion.div
          initial={{ opacity: 0, scale: 0.8 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ duration: 0.6, ease: "easeOut" }}
          className="font-display font-black tracking-tight leading-none text-[120px] sm:text-[160px] grad-text select-none lens-in"
          style={{ animationDelay: "0.1s" }}
          aria-label="404"
        >
          404
        </motion.div>

        {/* Card */}
        <motion.div
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.15, duration: 0.4 }}
          className="glass-surface glare rounded-2xl border border-surface-200/60 dark:border-white/[0.06] p-8 -mt-4 lens-in"
          style={{ animationDelay: "0.22s" }}
        >
          <h1 className="display font-display text-2xl font-bold text-surface-900 dark:text-white mb-2 tracking-tight">
            Page not found
          </h1>
          <p className="text-surface-500 dark:text-surface-400 text-sm leading-relaxed mb-8 max-w-sm mx-auto">
            The page you&apos;re looking for doesn&apos;t exist or has been moved to a
            different location.
          </p>

          <div className="flex items-center justify-center gap-3 flex-wrap">
            <button
              onClick={() => window.history.back()}
              className="pill-ghost inline-flex items-center gap-2"
            >
              <ArrowLeft className="w-4 h-4" />
              Go Back
            </button>
            <Link to="/dashboard" className="pill inline-flex items-center gap-2">
              <Home className="w-4 h-4" />
              Back to dashboard
            </Link>
          </div>
        </motion.div>
      </motion.div>
    </div>
  );
}
