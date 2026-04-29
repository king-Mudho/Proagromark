/**
 * lib/api/auth.api.ts
 * All API calls for authentication.
 * Typed against backend serializer contracts.
 */

import { api } from "@/lib/api-client";
import type { APIResponse, User } from "@/types";

// ─── Request Types ────────────────────────────────────────────────────────────

export interface RegisterPayload {
  first_name:       string;
  last_name:        string;
  email:            string;
  phone:            string;
  password:         string;
  confirm_password: string;
  role:             "FARMER" | "CUSTOMER" | "DRIVER";
}

export interface EmailLoginPayload {
  email:    string;
  password: string;
}

export interface PhoneLoginInitiatePayload {
  phone: string;
}

export interface PhoneLoginCompletePayload {
  phone:   string;
  code:    string;
  purpose: "LOGIN";
}

export interface OTPRequestPayload {
  phone?:   string;
  email?:   string;
  purpose:  "PHONE_VERIFY" | "LOGIN" | "PASSWORD_RESET" | "EMAIL_VERIFY";
}

export interface OTPVerifyPayload {
  phone?:  string;
  email?:  string;
  code:    string;
  purpose: string;
}

export interface ChangePasswordPayload {
  current_password: string;
  new_password:     string;
  confirm_password: string;
}

export interface ResetPasswordPayload {
  token:            string;
  new_password:     string;
  confirm_password: string;
}

// ─── Response Types ───────────────────────────────────────────────────────────

export interface AuthTokensWithUser {
  access:  string;
  refresh: string;
  user:    User;
}

// ─── API Functions ────────────────────────────────────────────────────────────

export const authApi = {
  register: (payload: RegisterPayload) =>
    api.post<APIResponse<User>>("/auth/register/", payload),

  loginEmail: (payload: EmailLoginPayload) =>
    api.post<APIResponse<AuthTokensWithUser>>("/auth/login/", payload),

  loginPhoneInitiate: (payload: PhoneLoginInitiatePayload) =>
    api.post<APIResponse<null>>("/auth/login/phone/initiate/", payload),

  loginPhoneComplete: (payload: PhoneLoginCompletePayload) =>
    api.post<APIResponse<AuthTokensWithUser>>("/auth/login/phone/complete/", payload),

  socialLogin: (payload: { provider: string; id_token: string; role?: string }) =>
    api.post<APIResponse<AuthTokensWithUser>>("/auth/social/", payload),

  requestOTP: (payload: OTPRequestPayload) =>
    api.post<APIResponse<null>>("/auth/otp/request/", payload),

  verifyPhone: (payload: OTPVerifyPayload) =>
    api.post<APIResponse<AuthTokensWithUser>>("/auth/otp/verify-phone/", payload),

  refreshToken: (refresh: string) =>
    api.post<APIResponse<{ access: string; refresh: string }>>("/auth/token/refresh/", { refresh }),

  logout: (refresh: string) =>
    api.post<APIResponse<null>>("/auth/token/blacklist/", { refresh }),

  getMe: () =>
    api.get<APIResponse<User>>("/auth/me/"),

  updateProfile: (data: FormData | { first_name?: string; last_name?: string }) =>
    api.patch<APIResponse<User>>("/auth/me/", data),

  changePassword: (payload: ChangePasswordPayload) =>
    api.post<APIResponse<null>>("/auth/password/change/", payload),

  forgotPassword: (email: string) =>
    api.post<APIResponse<null>>("/auth/password/forgot/", { email }),

  resetPassword: (payload: ResetPasswordPayload) =>
    api.post<APIResponse<null>>("/auth/password/reset/", payload),

  updateFCMToken: (fcm_token: string) =>
    api.post<APIResponse<null>>("/auth/fcm-token/", { fcm_token }),

  // ─── Addresses ─────────────────────────────────────────────────────────────
  listAddresses: () =>
    api.get<APIResponse<import("@/types").UserAddress[]>>("/auth/addresses/"),

  createAddress: (data: {
    label: string; line1: string; line2?: string;
    city: string; province: string; country?: string;
    latitude?: number; longitude?: number; is_default?: boolean;
  }) =>
    api.post<APIResponse<import("@/types").UserAddress>>("/auth/addresses/", data),

  updateAddress: (id: string, data: Partial<import("@/types").UserAddress>) =>
    api.patch<APIResponse<import("@/types").UserAddress>>(`/auth/addresses/${id}/`, data),

  deleteAddress: (id: string) =>
    api.delete<APIResponse<null>>(`/auth/addresses/${id}/`),

  setDefaultAddress: (id: string) =>
    api.post<APIResponse<import("@/types").UserAddress>>(`/auth/addresses/${id}/set-default/`, {}),
};
