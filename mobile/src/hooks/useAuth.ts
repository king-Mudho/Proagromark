/**
 * hooks/useAuth.ts (Mobile)
 */

import { useQueryClient, useMutation } from "@tanstack/react-query";
import { router } from "expo-router";
import Toast from "react-native-toast-message";
import { useAuthStore } from "@/store/auth.store";
import { authService } from "@/services/auth.service";

export function useAuth() {
  const queryClient = useQueryClient();
  const { setAuth, setUser, logout: clearAuth, user, isAuthenticated, tokens } = useAuthStore();

  const logoutMutation = useMutation({
    mutationFn: async () => {
      if (tokens?.refresh) {
        await authService.logout(tokens.refresh).catch(() => {});
      }
    },
    onSettled: async () => {
      await clearAuth();
      queryClient.clear();
      router.replace("/(auth)/login" as any);
    },
  });

  return {
    user,
    isAuthenticated,
    logout: logoutMutation,
  };
}
