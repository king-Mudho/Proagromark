/**
 * app/not-found.tsx
 * Rendered for any URL that does not match a route.
 * Server Component — no "use client" needed.
 */

import Link from "next/link";
import { Leaf, Home, Search } from "lucide-react";

export const metadata = { title: "Page Not Found | Proagromark" };

export default function NotFound() {
  return (
    <div className="min-h-screen bg-neutral-50 flex items-center justify-center p-6">
      <div className="max-w-md w-full text-center">
        {/* Brand mark */}
        <div className="h-16 w-16 rounded-2xl bg-brand-50 flex items-center justify-center mx-auto mb-6">
          <Leaf className="h-8 w-8 text-brand-600" />
        </div>

        {/* 404 */}
        <p className="text-6xl font-display font-bold text-brand-600 mb-4">404</p>
        <h1 className="text-display-sm text-neutral-900 mb-3">
          Page not found
        </h1>
        <p className="text-neutral-500 text-sm mb-8">
          The page you're looking for doesn't exist or has been moved.
        </p>

        {/* Actions */}
        <div className="flex flex-col sm:flex-row gap-3 justify-center">
          <Link href="/" className="btn-md btn-primary gap-2">
            <Home className="h-4 w-4" />
            Go home
          </Link>
          <Link href="/shop" className="btn-md btn-secondary gap-2">
            <Search className="h-4 w-4" />
            Browse marketplace
          </Link>
        </div>
      </div>
    </div>
  );
}
