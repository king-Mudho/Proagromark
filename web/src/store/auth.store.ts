/**
 * store/auth.store.ts
 * Global authentication state using Zustand.
 * Persists tokens to localStorage via tokenStorage helper.
 */

import { create } from "zustand";
import { devtools, subscribeWithSelector } from "zustand/middleware";
import type { User, AuthTokens } from "@/types";
import { tokenStorage } from "@/lib/api-client";

interface AuthStore {
  // State
  user: User | null;
  tokens: AuthTokens | null;
  isAuthenticated: boolean;
  isHydrated: boolean;

  // Actions
  setAuth: (user: User, tokens: AuthTokens) => void;
  setUser: (user: User) => void;
  logout: () => void;
  hydrate: () => void;
}

export const useAuthStore = create<AuthStore>()(
  devtools(
    subscribeWithSelector((set, get) => ({
      user: null,
      tokens: null,
      isAuthenticated: false,
      isHydrated: false,

      setAuth: (user, tokens) => {
        // Pass role so tokenStorage writes the pam_role cookie
        // that the Edge middleware reads for role-based routing
        tokenStorage.setTokens(tokens.access, tokens.refresh, user.role);
        set(
          { user, tokens, isAuthenticated: true },
          false,
          "auth/setAuth"
        );
      },

      setUser: (user) => {
        set({ user }, false, "auth/setUser");
      },

      logout: () => {
        tokenStorage.clearAll();
        set(
          { user: null, tokens: null, isAuthenticated: false },
          false,
          "auth/logout"
        );
      },

      hydrate: () => {
        const access = tokenStorage.getAccess();
        const refresh = tokenStorage.getRefresh();
        if (access && refresh) {
          set(
            { tokens: { access, refresh }, isAuthenticated: true, isHydrated: true },
            false,
            "auth/hydrate"
          );
        } else {
          set({ isHydrated: true }, false, "auth/hydrate");
        }
      },
    })),
    { name: "ProagromarkAuthStore" }
  )
);

// ─── Selectors ────────────────────────────────────────────────────────────────

export const selectUser = (s: AuthStore) => s.user;
export const selectIsAuthenticated = (s: AuthStore) => s.isAuthenticated;
export const selectUserRole = (s: AuthStore) => s.user?.role;
export const selectIsFarmer = (s: AuthStore) => s.user?.role === "FARMER";
export const selectIsCustomer = (s: AuthStore) => s.user?.role === "CUSTOMER";
export const selectIsDriver = (s: AuthStore) => s.user?.role === "DRIVER";
export const selectIsAdmin = (s: AuthStore) => s.user?.role === "ADMIN";
