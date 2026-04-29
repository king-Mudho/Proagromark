"use client";

import { useEffect } from "react";
import { useAuthStore } from "@/store/auth.store";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api-client";
import type { APIResponse, User } from "@/types";

/**
 * AuthHydrator
 * Rendered once in root layout. Reads tokens from localStorage,
 * sets isAuthenticated, then fetches the current user profile to
 * populate the user object.
 */
export function AuthHydrator() {
  const { hydrate, setUser, tokens, isHydrated } = useAuthStore();

  // Step 1: sync tokens from storage into store
  useEffect(() => {
    hydrate();
  }, [hydrate]);

  // Step 2: fetch user profile once tokens are hydrated
  useQuery({
    queryKey: ["auth", "me"],
    queryFn: async () => {
      const res = await api.get<APIResponse<User>>("/auth/me/");
      setUser(res.data);
      return res.data;
    },
    enabled: isHydrated && !!tokens,
    staleTime: 1000 * 60 * 5,
    retry: false,
  });

  return null; // renders nothing
}
