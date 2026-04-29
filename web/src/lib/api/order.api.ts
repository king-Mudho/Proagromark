/**
 * lib/api/order.api.ts
 */
import { api } from "@/lib/api-client";
import type { APIResponse, PaginatedResponse, Order, Cart } from "@/types";

export const orderApi = {
  // Cart
  getCart:    () => api.get<APIResponse<Cart>>("/orders/cart/"),
  addToCart:  (product_id: string, quantity: number) =>
    api.post<APIResponse<Cart>>("/orders/cart/", { product_id, quantity }),
  updateCartItem: (item_id: string, quantity: number) =>
    api.patch<APIResponse<Cart>>(`/orders/cart/items/${item_id}/`, { quantity }),
  removeCartItem: (item_id: string) =>
    api.delete<APIResponse<Cart>>(`/orders/cart/items/${item_id}/`),
  clearCart:  () => api.delete<APIResponse<null>>("/orders/cart/"),
  previewCart: () => api.get<APIResponse<Record<string, unknown>>>("/orders/cart/preview/"),

  // Checkout
  checkout: (data: { delivery_address_id: string; delivery_notes?: string; notes?: string }) =>
    api.post<APIResponse<Order>>("/orders/checkout/", data),

  // Customer orders
  getMyOrders: (params?: { status?: string; page?: number }) =>
    api.get<PaginatedResponse<Order>>("/orders/my-orders/", { params }),
  getMyOrder: (id: string) =>
    api.get<APIResponse<Order>>(`/orders/my-orders/${id}/`),
  cancelOrder: (id: string, reason: string) =>
    api.post<APIResponse<Order>>(`/orders/my-orders/${id}/cancel/`, { cancellation_reason: reason }),

  // Farmer orders
  getFarmerOrders: (params?: { status?: string; page?: number }) =>
    api.get<PaginatedResponse<Order>>("/orders/farmer-orders/", { params }),
  getFarmerOrder:  (id: string) =>
    api.get<APIResponse<Order>>(`/orders/farmer-orders/${id}/`),
  updateOrderStatus: (id: string, data: { status: string; note?: string; cancellation_reason?: string }) =>
    api.post<APIResponse<Order>>(`/orders/farmer-orders/${id}/status/`, data),
};
