/**
 * services/product.service.ts (Mobile)
 */
import { apiRequest } from "./api-client";
import type { APIResponse, PaginatedResponse, Product, ProductCategory } from "@/types";

export const productService = {
  // Public
  listMarketplace: (params?: Record<string, unknown>) =>
    apiRequest<PaginatedResponse<Product>>("get", "/products/", params),

  getFeatured: () =>
    apiRequest<APIResponse<Product[]>>("get", "/products/featured/"),

  getPublicDetail: (productId: string) =>
    apiRequest<APIResponse<Product>>("get", `/products/${productId}/`),

  listCategories: () =>
    apiRequest<APIResponse<ProductCategory[]>>("get", "/products/categories/"),

  // Farmer
  listMyProducts: (params?: Record<string, unknown>) =>
    apiRequest<PaginatedResponse<Product>>("get", "/products/mine/", params),

  createProduct: (data: Record<string, unknown>) =>
    apiRequest<APIResponse<Product>>("post", "/products/mine/", data),

  updateProduct: (productId: string, data: Record<string, unknown>) =>
    apiRequest<APIResponse<Product>>("patch", `/products/mine/${productId}/`, data),

  setStatus: (productId: string, status: string) =>
    apiRequest<APIResponse<Product>>("post", `/products/mine/${productId}/status/`, { status }),

  adjustInventory: (productId: string, data: Record<string, unknown>) =>
    apiRequest<APIResponse<{ stock_quantity: number; status: string }>>(
      "post", `/products/mine/${productId}/inventory/adjust/`, data
    ),
};
