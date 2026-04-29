/**
 * app/loading.tsx
 * Shown while any page segment is streaming or suspending.
 * Used as a fallback for React Suspense boundaries in the App Router.
 */

import { Leaf } from "lucide-react";

export default function GlobalLoading() {
  return (
    <div className="min-h-screen bg-neutral-50 flex items-center justify-center">
      <div className="flex flex-col items-center gap-4">
        {/* Animated brand mark */}
        <div className="relative">
          <div className="h-14 w-14 rounded-2xl bg-brand-600 flex items-center justify-center">
            <Leaf className="h-7 w-7 text-white" />
          </div>
          {/* Spinner ring */}
          <div className="absolute inset-0 rounded-2xl border-4 border-brand-200 border-t-brand-600 animate-spin" />
        </div>
        <p className="text-sm text-neutral-400 font-medium">Loading…</p>
      </div>
    </div>
  );
}
