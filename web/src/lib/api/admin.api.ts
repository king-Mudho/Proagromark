/**
 * lib/api/admin.api.ts
 */
import { api } from "@/lib/api-client";
import type { APIResponse, PaginatedResponse, User } from "@/types";

export interface DashboardSummary {
  period_days:              number;
  total_orders:             number;
  orders_delivered:         number;
  orders_cancelled:         number;
  total_revenue:            string;
  platform_commission:      string;
  new_users:                number;
  new_farmers:              number;
  new_customers:            number;
  payments_confirmed:       number;
  payments_failed:          number;
  deliveries_completed:     number;
  avg_payment_success_rate: number;
  today_orders:             number;
  today_revenue:            string;
  revenue_trend_7d:         number;
  chart_data: Array<{
    date:       string;
    revenue:    number;
    orders:     number;
    users:      number;
    commission: number;
  }>;
}

export interface LiveKPIs {
  today_orders:          number;
  pending_orders:        number;
  active_deliveries:     number;
  pending_kyc:           number;
  failed_payments_today: number;
  online_drivers:        number;
}

export const adminApi = {
  getDashboard: (days?: number) =>
    api.get<APIResponse<DashboardSummary>>("/admin-panel/dashboard/", { params: { days } }),

  getLiveKPIs: () =>
    api.get<APIResponse<LiveKPIs>>("/admin-panel/dashboard/live/"),

  getRevenueChart: (days?: number) =>
    api.get<APIResponse<unknown[]>>("/admin-panel/analytics/revenue/", { params: { days } }),

  getTopFarmers: (days?: number, limit?: number) =>
    api.get<APIResponse<unknown[]>>("/admin-panel/analytics/top-farmers/", { params: { days, limit } }),

  getTopProducts: (days?: number) =>
    api.get<APIResponse<unknown[]>>("/admin-panel/analytics/top-products/", { params: { days } }),

  getUserGrowth: (days?: number) =>
    api.get<APIResponse<unknown[]>>("/admin-panel/analytics/user-growth/", { params: { days } }),

  getKYCPipeline: () =>
    api.get<APIResponse<{ pending: number; approved: number; rejected: number }>>("/admin-panel/analytics/kyc-pipeline/"),

  // Users
  listUsers: (params?: { role?: string; search?: string; is_active?: boolean; page?: number }) =>
    api.get<PaginatedResponse<User>>("/admin-panel/users/", { params }),

  getUser: (id: string) =>
    api.get<APIResponse<User>>(`/admin-panel/users/${id}/`),

  updateUser: (id: string, data: { is_active: boolean; reason?: string }) =>
    api.patch<APIResponse<User>>(`/admin-panel/users/${id}/`, data),

  // Config
  listConfig: () =>
    api.get<APIResponse<unknown[]>>("/admin-panel/config/"),

  updateConfig: (key: string, value: string) =>
    api.patch<APIResponse<unknown>>(`/admin-panel/config/${key}/`, { value }),

  // Audit
  getAuditLog: (page?: number) =>
    api.get<PaginatedResponse<unknown>>("/admin-panel/audit-log/", { params: { page } }),

  // Farmer KYC management — backend uses single review endpoint with action param
  approveFarmerKYC: (farmerId: string) =>
    api.post<APIResponse<unknown>>(`/farmers/kyc/${farmerId}/review/`, {
      action: "approve",
    }),

  rejectFarmerKYC: (farmerId: string, reason: string) =>
    api.post<APIResponse<unknown>>(`/farmers/kyc/${farmerId}/review/`, {
      action:           "reject",
      rejection_reason: reason,
    }),

  // Platform-wide orders (admin view — uses dedicated admin-panel endpoint)
  listAllOrders: (params?: { status?: string; search?: string; page?: number }) =>
    api.get<PaginatedResponse<import("@/types").Order>>("/admin-panel/orders/", { params }),

  // Delivery management
  listAllDeliveries: (params?: { status?: string; page?: number }) =>
    api.get<PaginatedResponse<import("@/types").Delivery>>("/logistics/", { params }),

  assignDriver: (deliveryId: string, driverId: string) =>
    api.post<APIResponse<import("@/types").Delivery>>(`/logistics/${deliveryId}/assign/`, {
      driver_id: driverId,
    }),

  getAvailableDrivers: () =>
    api.get<APIResponse<import("@/types").DriverProfile[]>>("/logistics/available-drivers/"),
};
