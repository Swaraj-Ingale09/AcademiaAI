import { Component, type ReactNode } from "react";
import { AlertTriangle, RefreshCw } from "lucide-react";

interface Props {
  children: ReactNode;
  fallback?: ReactNode;
}

interface State {
  hasError: boolean;
  error: Error | null;
}

export default class ErrorBoundary extends Component<Props, State> {
  constructor(props: Props) {
    super(props);
    this.state = { hasError: false, error: null };
  }

  static getDerivedStateFromError(error: Error): State {
    return { hasError: true, error };
  }

  componentDidCatch(error: Error, errorInfo: React.ErrorInfo) {
    if (import.meta.env.PROD) {
      console.error("[AcademiaAI] Unhandled error:", error.message);
    } else {
      console.error("[AcademiaAI] ErrorBoundary caught:", error, errorInfo);
    }
  }

  handleReset = () => {
    this.setState({ hasError: false, error: null });
  };

  render() {
    if (this.state.hasError) {
      if (this.props.fallback) {
        return this.props.fallback;
      }

      return (
        <div className="flex min-h-[400px] items-center justify-center p-xl">
          <div className="w-full max-w-md rounded-lg border border-hairline bg-surface p-xl text-center">
            <div
              className="mx-auto mb-lg flex h-14 w-14 items-center justify-center rounded-md bg-raised text-flag"
              aria-hidden="true"
            >
              <AlertTriangle className="h-7 w-7" />
            </div>

            <h2 className="font-display text-title text-ink">Something went wrong</h2>
            <p className="mb-lg mt-xs text-body-sm leading-relaxed text-muted">
              An unexpected error occurred. Please try again or refresh the page.
            </p>

            {this.state.error && (
              <p
                className="mb-lg overflow-hidden text-ellipsis rounded-md border border-hairline bg-canvas p-md font-mono text-mono text-muted"
                role="alert"
              >
                {this.state.error.message}
              </p>
            )}

            <button
              type="button"
              onClick={this.handleReset}
              className="inline-flex h-11 items-center justify-center gap-2 rounded-pill bg-action px-sm text-label font-medium text-action-fg transition-colors duration-quick ease-ease hover:bg-action-pressed"
              aria-label="Try again"
            >
              <RefreshCw className="h-4 w-4" aria-hidden="true" />
              Try again
            </button>
          </div>
        </div>
      );
    }

    return this.props.children;
  }
}
