/**
 * lib/api/logistics.api.ts
 */
import { api } from "@/lib/api-client";
import type { APIResponse, PaginatedResponse, Delivery, DriverProfile } from "@/types";

export const logisticsApi = {
  // Admin
  listDeliveries: (params?: { status?: string; driver_id?: string; unassigned?: boolean }) =>
    api.get<PaginatedResponse<Delivery>>("/logistics/", { params }),

  getDelivery: (id: string) =>
    api.get<APIResponse<Delivery>>(`/logistics/${id}/`),

  assignDriver: (deliveryId: string, data: { driver_id: string; delivery_fee?: number; driver_fee?: number }) =>
    api.post<APIResponse<Delivery>>(`/logistics/${deliveryId}/assign/`, data),

  reassignDriver: (deliveryId: string, driverId: string) =>
    api.post<APIResponse<Delivery>>(`/logistics/${deliveryId}/reassign/`, { driver_id: driverId }),

  getAvailableDrivers: (city?: string) =>
    api.get<APIResponse<DriverProfile[]>>("/logistics/available-drivers/", { params: { city } }),

  getZones: () =>
    api.get<APIResponse<unknown[]>>("/logistics/zones/"),

  // Customer tracking
  trackDelivery: (orderId: string) =>
    api.get<APIResponse<Delivery>>(`/logistics/track/${orderId}/`),

  // Driver
  getDriverProfile: () =>
    api.get<APIResponse<DriverProfile>>("/drivers/profile/"),

  listDriverDeliveries: (params?: { status?: string; page?: number }) =>
    api.get<PaginatedResponse<Delivery>>("/drivers/deliveries/", { params }),

  updateStatus: (deliveryId: string, data: {
    status: string; note?: string;
    latitude?: number; longitude?: number; failure_reason?: string;
  }) => api.post<APIResponse<Delivery>>(`/drivers/deliveries/${deliveryId}/status/`, data),

  updateLocation: (data: {
    latitude: number; longitude: number;
    accuracy?: number; speed_kmh?: number; delivery_id?: string;
  }) => api.post<APIResponse<null>>("/drivers/location/", data),

  setAvailability: (is_available: boolean, is_online?: boolean) =>
    api.post<APIResponse<null>>("/drivers/availability/", { is_available, is_online }),

  getEarningsSummary: () =>
    api.get<APIResponse<Record<string, unknown>>>("/drivers/earnings/summary/"),
};
