"use client";

/**
 * app/error.tsx
 * Global error boundary for the Next.js App Router.
 * Catches unhandled runtime errors in any route segment.
 * Must be a Client Component (uses React error boundary protocol).
 */

import { useEffect } from "react";
import { AlertTriangle, RefreshCw, Home } from "lucide-react";
import Link from "next/link";

interface ErrorProps {
  error:  Error & { digest?: string };
  reset:  () => void;
}

export default function GlobalError({ error, reset }: ErrorProps) {
  useEffect(() => {
    // Log to your error tracking service here (e.g. Sentry)
    console.error("[GlobalError]", error);
  }, [error]);

  return (
    <div className="min-h-screen bg-neutral-50 flex items-center justify-center p-6">
      <div className="max-w-md w-full text-center">
        {/* Icon */}
        <div className="h-20 w-20 rounded-2xl bg-error-light flex items-center justify-center mx-auto mb-6">
          <AlertTriangle className="h-10 w-10 text-error" />
        </div>

        {/* Heading */}
        <h1 className="text-display-md text-neutral-900 mb-3">
          Something went wrong
        </h1>
        <p className="text-neutral-500 text-sm mb-2">
          An unexpected error occurred. Our team has been notified.
        </p>

        {/* Error detail (dev only) */}
        {process.env.NODE_ENV === "development" && (
          <div className="mt-4 mb-6 p-4 bg-neutral-100 rounded-xl text-left overflow-auto max-h-40">
            <p className="text-xs font-mono text-error break-all">
              {error.message}
            </p>
            {error.digest && (
              <p className="text-xs text-neutral-400 mt-1">
                Digest: {error.digest}
              </p>
            )}
          </div>
        )}

        {/* Actions */}
        <div className="flex flex-col sm:flex-row gap-3 justify-center mt-6">
          <button
            onClick={reset}
            className="btn-md btn-primary gap-2"
          >
            <RefreshCw className="h-4 w-4" />
            Try again
          </button>
          <Link href="/" className="btn-md btn-secondary gap-2">
            <Home className="h-4 w-4" />
            Go home
          </Link>
        </div>
      </div>
    </div>
  );
}
