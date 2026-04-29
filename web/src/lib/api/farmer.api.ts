/**
 * lib/api/farmer.api.ts
 */
import { api } from "@/lib/api-client";
import type { APIResponse, FarmerProfile, PaginatedResponse, Order, FarmerDashboardStats } from "@/types";

export const farmerApi = {
  // Profile
  getProfile: () =>
    api.get<APIResponse<FarmerProfile>>("/farmers/profile/"),

  updateProfile: (data: FormData | Record<string, unknown>) =>
    api.patch<APIResponse<FarmerProfile>>("/farmers/profile/", data),

  // Dashboard
  getDashboardStats: () =>
    api.get<APIResponse<FarmerDashboardStats>>("/farmers/dashboard/"),

  // KYC
  getKYCStatus: () =>
    api.get<APIResponse<{ kyc_status: string; kyc_rejection_reason: string }>>("/farmers/kyc/status/"),

  submitKYC: (data: FormData) =>
    api.postForm<APIResponse<FarmerProfile>>("/farmers/kyc/submit/", data),

  // Bank details
  getBankDetails: () =>
    api.get<APIResponse<Record<string, unknown> | null>>("/farmers/bank-details/"),

  upsertBankDetails: (data: Record<string, unknown>) =>
    api.put<APIResponse<Record<string, unknown>>>("/farmers/bank-details/", data),

  // Payouts
  getPayouts: (params?: { page?: number }) =>
    api.get<PaginatedResponse<unknown>>("/farmers/payouts/", { params }),

  getRatings: () =>
    api.get<APIResponse<unknown[]>>("/farmers/ratings/"),

  // Farmer orders (incoming orders from customers)
  getFarmerOrders: (params?: { status?: string; page?: number; search?: string }) =>
    api.get<PaginatedResponse<Order>>("/orders/farmer-orders/", { params }),

  getFarmerOrderDetail: (orderId: string) =>
    api.get<APIResponse<Order>>(`/orders/farmer-orders/${orderId}/`),

  updateOrderStatus: (orderId: string, status: string, note?: string) =>
    api.post<APIResponse<Order>>(`/orders/farmer-orders/${orderId}/status/`, { status, note }),

  addOrderNote: (orderId: string, body: string, visible_to_customer = false) =>
    api.post<APIResponse<unknown>>(`/orders/farmer-orders/${orderId}/notes/`, {
      body,
      is_visible_to_customer: visible_to_customer,
    }),

  // Accepting orders toggle
  getAcceptingOrders: () =>
    api.get<APIResponse<{ is_accepting_orders: boolean }>>("/farmers/accepting-orders/"),

  toggleAcceptingOrders: (accepting: boolean) =>
    api.post<APIResponse<{ is_accepting_orders: boolean }>>("/farmers/accepting-orders/", {
      is_accepting_orders: accepting,
    }),

  // Public
  listFarmers: (params?: Record<string, string>) =>
    api.get<PaginatedResponse<FarmerProfile>>("/farmers/", { params }),

  getFarmerPublic: (farmerId: string) =>
    api.get<APIResponse<FarmerProfile>>(`/farmers/${farmerId}/`),
};
