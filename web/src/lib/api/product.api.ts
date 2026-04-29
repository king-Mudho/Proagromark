/**
 * lib/api/product.api.ts
 */
import { api } from "@/lib/api-client";
import type { APIResponse, PaginatedResponse, Product, ProductCategory } from "@/types";

export interface ProductFilters {
  search?:     string;
  category?:   string;
  farmer_id?:  string;
  min_price?:  number;
  max_price?:  number;
  unit?:       string;
  is_organic?: boolean;
  in_stock?:   boolean;
  is_featured?: boolean;
  province?:   string;
  ordering?:   string;
  page?:       number;
  page_size?:  number;
}

export const productApi = {
  // Public
  listMarketplace: (params?: ProductFilters) =>
    api.get<PaginatedResponse<Product>>("/products/", { params }),

  getFeatured: () =>
    api.get<APIResponse<Product[]>>("/products/featured/"),

  getPublicDetail: (productId: string) =>
    api.get<APIResponse<Product>>(`/products/${productId}/`),

  listCategories: () =>
    api.get<APIResponse<ProductCategory[]>>("/products/categories/"),

  // Farmer CRUD
  listMyProducts: (params?: { status?: string; search?: string; page?: number }) =>
    api.get<PaginatedResponse<Product>>("/products/mine/", { params }),

  getMyProduct: (productId: string) =>
    api.get<APIResponse<Product>>(`/products/mine/${productId}/`),

  createProduct: (data: Record<string, unknown>) =>
    api.post<APIResponse<Product>>("/products/mine/", data),

  updateProduct: (productId: string, data: Record<string, unknown>) =>
    api.patch<APIResponse<Product>>(`/products/mine/${productId}/`, data),

  setStatus: (productId: string, status: string) =>
    api.post<APIResponse<Product>>(`/products/mine/${productId}/status/`, { status }),

  deleteProduct: (productId: string) =>
    api.delete<APIResponse<null>>(`/products/mine/${productId}/`),

  // Images
  uploadImage: (productId: string, formData: FormData) =>
    api.postForm<APIResponse<Record<string, unknown>>>(`/products/mine/${productId}/images/`, formData),

  deleteImage: (productId: string, imageId: string) =>
    api.delete<APIResponse<null>>(`/products/mine/${productId}/images/${imageId}/`),

  setPrimaryImage: (productId: string, imageId: string) =>
    api.post<APIResponse<Record<string, unknown>>>(`/products/mine/${productId}/images/${imageId}/set-primary/`, {}),

  // Inventory
  adjustInventory: (productId: string, data: { quantity_change: number; reason: string; notes?: string }) =>
    api.post<APIResponse<{ stock_quantity: number; status: string }>>(`/products/mine/${productId}/inventory/adjust/`, data),

  getInventoryLogs: (productId: string) =>
    api.get<APIResponse<unknown[]>>(`/products/mine/${productId}/inventory/logs/`),

  // Price history
  getPriceHistory: (productId: string) =>
    api.get<APIResponse<unknown[]>>(`/products/mine/${productId}/price-history/`),
};
