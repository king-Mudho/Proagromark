/**
 * services/logistics.service.ts (Mobile)
 */
import { apiRequest } from "./api-client";
import type { APIResponse, PaginatedResponse, Delivery, DriverProfile } from "@/types";

export const logisticsApi = {
  // Driver
  getDriverDeliveries: (params?: { status?: string }) =>
    apiRequest<PaginatedResponse<Delivery>>("get", "/drivers/deliveries/", params),

  getDriverDelivery: (id: string) =>
    apiRequest<APIResponse<Delivery>>("get", `/drivers/deliveries/${id}/`),

  updateDeliveryStatus: (id: string, data: {
    status: string; note?: string;
    latitude?: number; longitude?: number; failure_reason?: string;
  }) => apiRequest<APIResponse<Delivery>>("post", `/drivers/deliveries/${id}/status/`, data),

  updateLocation: (data: {
    latitude: number; longitude: number;
    accuracy?: number; speed_kmh?: number; delivery_id?: string;
  }) => apiRequest<APIResponse<null>>("post", "/drivers/location/", data),

  setAvailability: (is_available: boolean, is_online?: boolean) =>
    apiRequest<APIResponse<null>>("post", "/drivers/availability/", { is_available, is_online }),

  getEarningsSummary: () =>
    apiRequest<APIResponse<Record<string, unknown>>>("get", "/drivers/earnings/summary/"),

  getEarnings: () =>
    apiRequest<PaginatedResponse<unknown>>("get", "/drivers/earnings/"),

  // Customer tracking
  trackDelivery: (orderId: string) =>
    apiRequest<APIResponse<Delivery>>("get", `/logistics/track/${orderId}/`),
};
