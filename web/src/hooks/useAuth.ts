/**
 * hooks/useAuth.ts
 * Single hook for all authentication actions.
 * Wraps API calls with React Query mutations + store updates.
 */

"use client";

import { useRouter } from "next/navigation";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import toast from "react-hot-toast";
import { useAuthStore } from "@/store/auth.store";
import { authApi } from "@/lib/api/auth.api";
import { tokenStorage } from "@/lib/api-client";
import type {
  RegisterPayload,
  EmailLoginPayload,
  PhoneLoginInitiatePayload,
  PhoneLoginCompletePayload,
  ChangePasswordPayload,
  ResetPasswordPayload,
} from "@/lib/api/auth.api";

export function useAuth() {
  const router      = useRouter();
  const queryClient = useQueryClient();
  const { setAuth, setUser, logout: clearAuth, user, isAuthenticated, tokens } = useAuthStore();

  // ─── Register ───────────────────────────────────────────────────────────────

  const registerMutation = useMutation({
    mutationFn: (payload: RegisterPayload) => authApi.register(payload),
    onSuccess: (res) => {
      toast.success("Account created! Please verify your phone number.");
      router.push(`/auth/verify-phone?email=${res.data.email}`);
    },
    onError: (err: any) => {
      toast.error(err.message || "Registration failed.");
    },
  });

  // ─── Email Login ─────────────────────────────────────────────────────────────

  const loginEmailMutation = useMutation({
    mutationFn: (payload: EmailLoginPayload) => authApi.loginEmail(payload),
    onSuccess: (res) => {
      const { access, refresh, user } = res.data;
      setAuth(user, { access, refresh });
      toast.success(`Welcome back, ${user.first_name}!`);
      redirectByRole(user.role);
    },
    onError: (err: any) => {
      toast.error(err.message || "Login failed. Check your credentials.");
    },
  });

  // ─── Phone Login Step 1 ───────────────────────────────────────────────────────

  const phoneLoginInitiateMutation = useMutation({
    mutationFn: (payload: PhoneLoginInitiatePayload) => authApi.loginPhoneInitiate(payload),
    onSuccess: () => {
      toast.success("OTP sent to your phone.");
    },
    onError: (err: any) => {
      toast.error(err.message || "Could not send OTP.");
    },
  });

  // ─── Phone Login Step 2 ───────────────────────────────────────────────────────

  const phoneLoginCompleteMutation = useMutation({
    mutationFn: (payload: PhoneLoginCompletePayload) => authApi.loginPhoneComplete(payload),
    onSuccess: (res) => {
      const { access, refresh, user } = res.data;
      setAuth(user, { access, refresh });
      toast.success(`Welcome back, ${user.first_name}!`);
      redirectByRole(user.role);
    },
    onError: (err: any) => {
      toast.error(err.message || "Invalid OTP. Please try again.");
    },
  });

  // ─── Verify Phone ─────────────────────────────────────────────────────────────

  const verifyPhoneMutation = useMutation({
    mutationFn: (payload: { phone?: string; email?: string; code: string }) =>
      authApi.verifyPhone({ ...payload, purpose: "PHONE_VERIFY" }),
    onSuccess: (res) => {
      const { access, refresh, user } = res.data;
      setAuth(user, { access, refresh });
      toast.success("Phone verified! Your account is now active.");
      redirectByRole(user.role);
    },
    onError: (err: any) => {
      toast.error(err.message || "Verification failed.");
    },
  });

  // ─── Logout ──────────────────────────────────────────────────────────────────

  const logoutMutation = useMutation({
    mutationFn: async () => {
      if (tokens?.refresh) {
        await authApi.logout(tokens.refresh).catch(() => {}); // best-effort
      }
    },
    onSettled: () => {
      clearAuth();
      queryClient.clear();
      router.replace("/auth/login");
    },
  });

  // ─── Change Password ──────────────────────────────────────────────────────────

  const changePasswordMutation = useMutation({
    mutationFn: (payload: ChangePasswordPayload) => authApi.changePassword(payload),
    onSuccess: () => {
      toast.success("Password changed successfully.");
    },
    onError: (err: any) => {
      toast.error(err.message || "Failed to change password.");
    },
  });

  // ─── Forgot Password ──────────────────────────────────────────────────────────

  const forgotPasswordMutation = useMutation({
    mutationFn: (email: string) => authApi.forgotPassword(email),
    onSuccess: () => {
      toast.success("If your account exists, a reset link has been sent.");
    },
  });

  // ─── Reset Password ───────────────────────────────────────────────────────────

  const resetPasswordMutation = useMutation({
    mutationFn: (payload: ResetPasswordPayload) => authApi.resetPassword(payload),
    onSuccess: () => {
      toast.success("Password reset! Please log in.");
      router.push("/auth/login");
    },
    onError: (err: any) => {
      toast.error(err.message || "Reset failed. Link may be expired.");
    },
  });

  // ─── Role-based redirect ──────────────────────────────────────────────────────

  function redirectByRole(role: string) {
    const redirectMap: Record<string, string> = {
      CUSTOMER: "/shop",
      FARMER:   "/dashboard",
      DRIVER:   "/deliveries",
      ADMIN:    "/admin",
    };
    router.replace(redirectMap[role] || "/");
  }

  return {
    user,
    isAuthenticated,

    register:            registerMutation,
    loginEmail:          loginEmailMutation,
    loginPhoneInitiate:  phoneLoginInitiateMutation,
    loginPhoneComplete:  phoneLoginCompleteMutation,
    verifyPhone:         verifyPhoneMutation,
    logout:              logoutMutation,
    changePassword:      changePasswordMutation,
    forgotPassword:      forgotPasswordMutation,
    resetPassword:       resetPasswordMutation,
  };
}
