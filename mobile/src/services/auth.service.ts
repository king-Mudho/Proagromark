/**
 * services/auth.service.ts (Mobile)
 * All auth API calls for React Native.
 */

import { apiRequest } from "./api-client";
import type { APIResponse, User } from "@/types";

export interface AuthTokensWithUser {
  access:  string;
  refresh: string;
  user:    User;
}

export const authService = {
  register: (payload: {
    first_name: string; last_name: string;
    email: string; phone: string;
    password: string; confirm_password: string;
    role: string;
  }) => apiRequest<APIResponse<User>>("post", "/auth/register/", payload),

  loginEmail: (payload: { email: string; password: string }) =>
    apiRequest<APIResponse<AuthTokensWithUser>>("post", "/auth/login/", payload),

  loginPhoneInitiate: (phone: string) =>
    apiRequest<APIResponse<null>>("post", "/auth/login/phone/initiate/", { phone }),

  loginPhoneComplete: (phone: string, code: string) =>
    apiRequest<APIResponse<AuthTokensWithUser>>("post", "/auth/login/phone/complete/", {
      phone, code, purpose: "LOGIN",
    }),

  verifyPhone: (phone: string, code: string) =>
    apiRequest<APIResponse<User>>("post", "/auth/otp/verify-phone/", {
      phone, code, purpose: "PHONE_VERIFY",
    }),

  requestOTP: (phone: string, purpose: string) =>
    apiRequest<APIResponse<null>>("post", "/auth/otp/request/", { phone, purpose }),

  getMe: () =>
    apiRequest<APIResponse<User>>("get", "/auth/me/"),

  updateFCMToken: (fcm_token: string) =>
    apiRequest<APIResponse<null>>("post", "/auth/fcm-token/", { fcm_token }),

  logout: (refresh: string) =>
    apiRequest<APIResponse<null>>("post", "/auth/token/blacklist/", { refresh }),
};
