/**
 * services/order.service.ts (Mobile)
 */
import { apiRequest, offlineQueue } from "./api-client";
import type { APIResponse, PaginatedResponse, Order, Cart } from "@/types";

export const orderService = {
  getCart:    () => apiRequest<APIResponse<Cart>>("get", "/orders/cart/"),

  addToCart:  (product_id: string, quantity: number) =>
    apiRequest<APIResponse<Cart>>("post", "/orders/cart/", { product_id, quantity },
      { queueIfOffline: true }),

  updateCartItem: (item_id: string, quantity: number) =>
    apiRequest<APIResponse<Cart>>("patch", `/orders/cart/items/${item_id}/`, { quantity }),

  removeCartItem: (item_id: string) =>
    apiRequest<APIResponse<Cart>>("delete", `/orders/cart/items/${item_id}/`),

  clearCart:  () => apiRequest<APIResponse<null>>("delete", "/orders/cart/"),

  checkout:   (data: { delivery_address_id: string; delivery_notes?: string }) =>
    apiRequest<APIResponse<Order>>("post", "/orders/checkout/", data),

  getMyOrders: (params?: { status?: string; page?: number }) =>
    apiRequest<PaginatedResponse<Order>>("get", "/orders/my-orders/", params),

  getMyOrder:  (id: string) =>
    apiRequest<APIResponse<Order>>("get", `/orders/my-orders/${id}/`),

  cancelOrder: (id: string, reason: string) =>
    apiRequest<APIResponse<Order>>("post", `/orders/my-orders/${id}/cancel/`, {
      cancellation_reason: reason,
    }),

  // Farmer
  getFarmerOrders: (params?: { status?: string }) =>
    apiRequest<PaginatedResponse<Order>>("get", "/orders/farmer-orders/", params),

  getFarmerOrder: (id: string) =>
    apiRequest<APIResponse<Order>>("get", `/orders/farmer-orders/${id}/`),

  updateOrderStatus: (id: string, data: { status: string; note?: string; cancellation_reason?: string }) =>
    apiRequest<APIResponse<Order>>("post", `/orders/farmer-orders/${id}/status/`, data),
};
