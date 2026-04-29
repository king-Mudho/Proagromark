/**
 * lib/api/customer.api.ts
 */
import { api } from "@/lib/api-client";
import type { APIResponse, PaginatedResponse } from "@/types";

export const customerApi = {
  getProfile: () =>
    api.get<APIResponse<Record<string, unknown>>>("/customers/profile/"),

  updateProfile: (data: { preferred_province?: string; preferred_categories?: string[] }) =>
    api.patch<APIResponse<Record<string, unknown>>>("/customers/profile/", data),

  getWishlist: () =>
    api.get<APIResponse<unknown[]>>("/customers/wishlist/"),

  toggleWishlist: (product_id: string) =>
    api.post<APIResponse<{ action: string; product_id: string }>>("/customers/wishlist/", { product_id }),

  getSearchHistory: () =>
    api.get<APIResponse<unknown[]>>("/customers/search-history/"),

  clearSearchHistory: () =>
    api.delete<APIResponse<null>>("/customers/search-history/"),

  createReview: (data: {
    product_id: string;
    order_id: string;
    score: number;
    title?: string;
    body?: string;
  }) => api.post<APIResponse<unknown>>("/customers/reviews/", data),
};
