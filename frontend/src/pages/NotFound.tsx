import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import { ArrowLeft, Home } from "lucide-react";
import { Button, Panel } from "@/ui";

export default function NotFound() {
  return (
    <div className="relative flex min-h-screen items-center justify-center overflow-hidden bg-canvas px-4">
      <motion.div
        initial={{ opacity: 0, y: 24 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.7, ease: [0.16, 1, 0.3, 1] }}
        className="relative z-10 w-full max-w-lg"
      >
        {/* Folio marker */}
        <div className="mb-md flex items-center gap-md">
          <span className="font-mono text-mono uppercase tracking-[0.2em] text-muted">
            interlude · lost folio
          </span>
          <span className="h-px flex-1 bg-hairline" aria-hidden="true" />
        </div>

        {/* The number */}
        <motion.p
          initial={{ opacity: 0, scale: 0.92 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ duration: 0.7, ease: [0.16, 1, 0.3, 1] }}
          className="font-display text-display-xl leading-none text-ink select-none"
          aria-label="404"
        >
          404
        </motion.p>

        <Panel className="-mt-4">
          <h1 className="font-display text-title text-ink">Page not found</h1>
          <p className="mb-lg mt-xs max-w-measure text-body-sm leading-relaxed text-muted">
            The page you're looking for doesn't exist or has been moved to a
            different location.
          </p>

          <div className="flex flex-wrap items-center gap-xs">
            <Button variant="secondary" onClick={() => window.history.back()}>
              <ArrowLeft className="h-4 w-4" aria-hidden="true" />
              Go back
            </Button>
            <Link
              to="/dashboard"
              className="inline-flex h-11 items-center justify-center gap-2 rounded-pill bg-ink px-sm text-label font-medium text-canvas transition-opacity duration-quick ease-ease hover:opacity-85"
            >
              <Home className="h-4 w-4" aria-hidden="true" />
              Back to dashboard
            </Link>
          </div>
        </Panel>
      </motion.div>
    </div>
  );
}
