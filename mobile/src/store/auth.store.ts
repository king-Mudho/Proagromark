/**
 * store/auth.store.ts (Mobile)
 * Zustand auth store with SecureStore persistence + biometric unlock.
 */

import { create } from "zustand";
import { subscribeWithSelector } from "zustand/middleware";
import * as LocalAuthentication from "expo-local-authentication";
import { secureTokenStorage } from "@/services/api-client";
import type { User, AuthTokens } from "@/types";

interface MobileAuthStore {
  user: User | null;
  tokens: AuthTokens | null;
  isAuthenticated: boolean;
  isHydrated: boolean;
  biometricAvailable: boolean;
  biometricEnabled: boolean;

  // Actions
  setAuth: (user: User, tokens: AuthTokens) => Promise<void>;
  setUser: (user: User) => void;
  logout: () => Promise<void>;
  hydrate: () => Promise<void>;
  checkBiometric: () => Promise<void>;
  authenticateWithBiometric: () => Promise<boolean>;
  setBiometricEnabled: (enabled: boolean) => void;
}

export const useAuthStore = create<MobileAuthStore>()(
  subscribeWithSelector((set, get) => ({
    user: null,
    tokens: null,
    isAuthenticated: false,
    isHydrated: false,
    biometricAvailable: false,
    biometricEnabled: false,

    setAuth: async (user, tokens) => {
      await secureTokenStorage.setTokens(tokens.access, tokens.refresh);
      set({ user, tokens, isAuthenticated: true });
    },

    setUser: (user) => set({ user }),

    logout: async () => {
      await secureTokenStorage.clearAll();
      set({ user: null, tokens: null, isAuthenticated: false });
    },

    hydrate: async () => {
      try {
        const [access, refresh] = await Promise.all([
          secureTokenStorage.getAccess(),
          secureTokenStorage.getRefresh(),
        ]);
        if (access && refresh) {
          set({ tokens: { access, refresh }, isAuthenticated: true });
        }
      } catch (err) {
        console.warn("Auth hydration failed:", err);
      } finally {
        set({ isHydrated: true });
      }
    },

    checkBiometric: async () => {
      const compatible = await LocalAuthentication.hasHardwareAsync();
      const enrolled = await LocalAuthentication.isEnrolledAsync();
      set({ biometricAvailable: compatible && enrolled });
    },

    authenticateWithBiometric: async () => {
      const result = await LocalAuthentication.authenticateAsync({
        promptMessage: "Unlock Proagromark",
        fallbackLabel: "Use PIN",
        disableDeviceFallback: false,
      });
      return result.success;
    },

    setBiometricEnabled: (enabled) => set({ biometricEnabled: enabled }),
  }))
);

// Selectors
export const selectUser = (s: MobileAuthStore) => s.user;
export const selectIsAuthenticated = (s: MobileAuthStore) => s.isAuthenticated;
export const selectUserRole = (s: MobileAuthStore) => s.user?.role;
export const selectIsFarmer = (s: MobileAuthStore) => s.user?.role === "FARMER";
export const selectIsCustomer = (s: MobileAuthStore) => s.user?.role === "CUSTOMER";
export const selectIsDriver = (s: MobileAuthStore) => s.user?.role === "DRIVER";
