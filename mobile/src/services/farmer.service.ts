/**
 * services/farmer.service.ts (Mobile)
 */
import { apiRequest } from "./api-client";
import type { APIResponse, FarmerProfile } from "@/types";

export const farmerService = {
  getProfile: () =>
    apiRequest<APIResponse<FarmerProfile>>("get", "/farmers/profile/"),

  updateProfile: (data: Record<string, unknown>) =>
    apiRequest<APIResponse<FarmerProfile>>("patch", "/farmers/profile/", data),

  getDashboard: () =>
    apiRequest<APIResponse<Record<string, unknown>>>("get", "/farmers/dashboard/"),

  getKYCStatus: () =>
    apiRequest<APIResponse<Record<string, unknown>>>("get", "/farmers/kyc/status/"),

  submitKYC: (data: FormData) =>
    apiRequest<APIResponse<FarmerProfile>>("post", "/farmers/kyc/submit/", data),

  getBankDetails: () =>
    apiRequest<APIResponse<Record<string, unknown> | null>>("get", "/farmers/bank-details/"),

  upsertBankDetails: (data: Record<string, unknown>) =>
    apiRequest<APIResponse<Record<string, unknown>>>("put", "/farmers/bank-details/", data),

  getPayouts: () =>
    apiRequest<APIResponse<unknown[]>>("get", "/farmers/payouts/"),

  getRatings: () =>
    apiRequest<APIResponse<unknown[]>>("get", "/farmers/ratings/"),
};
