/**
 * lib/api/products.api.ts
 *
 * ⚠️  DEPRECATED — this file is kept only for backward-import compatibility.
 * All product API calls have been consolidated into product.api.ts
 * Do not add new exports here. Import from product.api.ts directly.
 */

export { productApi as productsApi, productApi } from "./product.api";
export type { ProductFilters } from "./product.api";
