/**
 * services/customer.service.ts (Mobile)
 */
import { apiRequest } from "./api-client";
import type { APIResponse } from "@/types";

export const customerService = {
  getProfile: () =>
    apiRequest<APIResponse<Record<string, unknown>>>("get", "/customers/profile/"),

  updateProfile: (data: Record<string, unknown>) =>
    apiRequest<APIResponse<Record<string, unknown>>>("patch", "/customers/profile/", data),

  getWishlist: () =>
    apiRequest<APIResponse<unknown[]>>("get", "/customers/wishlist/"),

  toggleWishlist: (product_id: string) =>
    apiRequest<APIResponse<{ action: string; product_id: string }>>(
      "post", "/customers/wishlist/", { product_id }
    ),

  getSearchHistory: () =>
    apiRequest<APIResponse<unknown[]>>("get", "/customers/search-history/"),

  clearSearchHistory: () =>
    apiRequest<APIResponse<null>>("delete", "/customers/search-history/"),

  submitReview: (data: {
    product_id: string; order_id: string;
    score: number; title?: string; body?: string;
  }) => apiRequest<APIResponse<unknown>>("post", "/customers/reviews/", data),
};
