"use client";

/**
 * app/page.tsx
 * Root page — intelligent redirect based on auth state and role.
 * Middleware handles unauthenticated users; this handles authenticated ones.
 */

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuthStore, selectIsAuthenticated, selectUserRole } from "@/store/auth.store";
import GlobalLoading from "./loading";

const ROLE_HOME: Record<string, string> = {
  FARMER:   "/dashboard",
  CUSTOMER: "/shop",
  DRIVER:   "/deliveries",
  ADMIN:    "/admin/dashboard",
};

export default function RootPage() {
  const router        = useRouter();
  const isAuthenticated = useAuthStore(selectIsAuthenticated);
  const role          = useAuthStore(selectUserRole);
  const isHydrated    = useAuthStore((s) => s.isHydrated);

  useEffect(() => {
    if (!isHydrated) return;

    if (!isAuthenticated) {
      router.replace("/auth/login");
      return;
    }

    const home = role ? ROLE_HOME[role] : null;
    if (home) {
      router.replace(home);
    } else {
      // Fallback — role unknown, go to login
      router.replace("/auth/login");
    }
  }, [isHydrated, isAuthenticated, role, router]);

  // Show loading spinner while deciding
  return <GlobalLoading />;
}
