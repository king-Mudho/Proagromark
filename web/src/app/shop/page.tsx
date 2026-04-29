"use client";

import { useState, useCallback, useRef } from "react";
import { useQuery } from "@tanstack/react-query";
import { motion, AnimatePresence } from "framer-motion";
import {
  Search, SlidersHorizontal, X, Heart, ShoppingCart,
  Star, Package, Leaf, ChevronDown,
} from "lucide-react";
import Image from "next/image";
import Link from "next/link";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { productApi, type ProductFilters } from "@/lib/api/product.api";
import { customerApi } from "@/lib/api/customer.api";
import { useAuthStore } from "@/store/auth.store";
import type { Product } from "@/types";

// ─── Product Card ─────────────────────────────────────────────────────────────

function ProductCard({ product }: { product: Product }) {
  const queryClient = useQueryClient();
  const isCustomer  = useAuthStore((s) => s.user?.role === "CUSTOMER");

  const wishlistMutation = useMutation({
    mutationFn: () => customerApi.toggleWishlist(product.id),
    onSuccess:  () => queryClient.invalidateQueries({ queryKey: ["customer", "wishlist"] }),
  });

  const primaryImage = product.images?.find((img) => img.is_primary)?.image_url
    || product.images?.[0]?.image_url;

  return (
    <motion.div
      layout
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      className="card group overflow-hidden"
    >
      {/* Image */}
      <div className="relative h-48 bg-neutral-100 overflow-hidden">
        {primaryImage ? (
          <Image
            src={primaryImage}
            alt={product.name}
            fill
            className="object-cover group-hover:scale-105 transition-transform duration-300"
          />
        ) : (
          <div className="h-full flex items-center justify-center">
            <Package className="h-12 w-12 text-neutral-200" />
          </div>
        )}

        {/* Badges */}
        <div className="absolute top-2 left-2 flex flex-col gap-1">
          {product.is_organic && (
            <span className="badge bg-brand-100 text-brand-700 text-2xs font-semibold">
              <Leaf className="h-2.5 w-2.5" /> Organic
            </span>
          )}
          {product.discount_percent && (
            <span className="badge bg-error-light text-error text-2xs font-semibold">
              -{product.discount_percent}%
            </span>
          )}
          {!product.is_in_stock && (
            <span className="badge bg-neutral-200 text-neutral-600 text-2xs">Out of stock</span>
          )}
        </div>

        {/* Wishlist button */}
        {isCustomer && (
          <button
            onClick={(e) => { e.preventDefault(); wishlistMutation.mutate(); }}
            className="absolute top-2 right-2 h-8 w-8 rounded-full bg-white/90 backdrop-blur-sm
                       shadow flex items-center justify-center opacity-0 group-hover:opacity-100
                       transition-all hover:scale-110 active:scale-95"
          >
            <Heart className="h-4 w-4 text-neutral-400 hover:text-red-500 transition-colors" />
          </button>
        )}
      </div>

      {/* Content */}
      <div className="p-4">
        <Link href={`/shop/products/${product.id}`} className="block">
          <p className="font-semibold text-neutral-900 text-sm leading-snug line-clamp-2 hover:text-brand-600 transition-colors">
            {product.name}
          </p>
        </Link>

        <Link href={`/farmers/${product.farmer_id}`} className="block mt-1">
          <p className="text-xs text-neutral-500 hover:text-brand-600 transition-colors truncate">
            {product.farmer_name}
          </p>
        </Link>

        {/* Rating */}
        {Number(product.rating) > 0 && (
          <div className="flex items-center gap-1 mt-1.5">
            <Star className="h-3 w-3 text-yellow-400 fill-yellow-400" />
            <span className="text-xs text-neutral-600 font-medium">{Number(product.rating).toFixed(1)}</span>
            <span className="text-xs text-neutral-400">({product.review_count})</span>
          </div>
        )}

        {/* Price + CTA */}
        <div className="flex items-center justify-between mt-3">
          <div>
            <span className="text-brand-700 font-bold text-sm">
              ${product.price}/{product.unit?.toLowerCase()}
            </span>
            {product.compare_at_price && (
              <span className="text-neutral-400 text-xs line-through ml-1.5">
                ${product.compare_at_price}
              </span>
            )}
          </div>
          <Link
            href={`/shop/products/${product.id}`}
            className={`h-8 w-8 rounded-lg flex items-center justify-center text-white transition-colors
              ${product.is_in_stock
                ? "bg-brand-600 hover:bg-brand-700"
                : "bg-neutral-200 cursor-not-allowed pointer-events-none"}`}
          >
            <ShoppingCart className="h-4 w-4" />
          </Link>
        </div>
      </div>
    </motion.div>
  );
}

// ─── Product Grid Skeleton ─────────────────────────────────────────────────────

function ProductGridSkeleton() {
  return (
    <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-4">
      {Array.from({ length: 12 }).map((_, i) => (
        <div key={i} className="card overflow-hidden">
          <div className="skeleton h-48 w-full rounded-none" />
          <div className="p-4 space-y-2">
            <div className="skeleton h-4 w-3/4 rounded" />
            <div className="skeleton h-3 w-1/2 rounded" />
            <div className="skeleton h-4 w-1/3 rounded mt-3" />
          </div>
        </div>
      ))}
    </div>
  );
}

// ─── Filters Sidebar ──────────────────────────────────────────────────────────

function FilterPanel({
  filters, onChange, onClose,
}: {
  filters: ProductFilters;
  onChange: (f: Partial<ProductFilters>) => void;
  onClose: () => void;
}) {
  const { data: catData } = useQuery({
    queryKey: ["categories"],
    queryFn:  () => productApi.listCategories(),
    staleTime: Infinity,
  });

  const categories = (catData as any)?.data ?? [];

  return (
    <motion.aside
      initial={{ opacity: 0, x: -16 }}
      animate={{ opacity: 1, x: 0 }}
      exit={{ opacity: 0, x: -16 }}
      className="card p-5 w-72 shrink-0"
    >
      <div className="flex items-center justify-between mb-5">
        <h3 className="font-display font-semibold text-neutral-900">Filters</h3>
        <button onClick={onClose} className="text-neutral-400 hover:text-neutral-600 lg:hidden">
          <X className="h-4 w-4" />
        </button>
      </div>

      {/* Category */}
      <div className="mb-5">
        <p className="text-xs font-semibold text-neutral-500 uppercase tracking-wide mb-3">Category</p>
        <div className="space-y-1">
          <button
            onClick={() => onChange({ category: undefined })}
            className={`w-full text-left px-3 py-2 rounded-lg text-sm transition-colors
              ${!filters.category ? "bg-brand-50 text-brand-700 font-medium" : "hover:bg-neutral-50 text-neutral-600"}`}
          >
            All Categories
          </button>
          {categories.map((cat: any) => (
            <button
              key={cat.slug}
              onClick={() => onChange({ category: cat.slug })}
              className={`w-full text-left px-3 py-2 rounded-lg text-sm transition-colors
                ${filters.category === cat.slug ? "bg-brand-50 text-brand-700 font-medium" : "hover:bg-neutral-50 text-neutral-600"}`}
            >
              {cat.icon} {cat.name}
            </button>
          ))}
        </div>
      </div>

      {/* Price Range */}
      <div className="mb-5">
        <p className="text-xs font-semibold text-neutral-500 uppercase tracking-wide mb-3">Price Range</p>
        <div className="flex gap-2">
          <input
            type="number"
            placeholder="Min"
            value={filters.min_price ?? ""}
            onChange={(e) => onChange({ min_price: e.target.value ? Number(e.target.value) : undefined })}
            className="input text-sm py-2"
          />
          <input
            type="number"
            placeholder="Max"
            value={filters.max_price ?? ""}
            onChange={(e) => onChange({ max_price: e.target.value ? Number(e.target.value) : undefined })}
            className="input text-sm py-2"
          />
        </div>
      </div>

      {/* Toggles */}
      <div className="space-y-3">
        <p className="text-xs font-semibold text-neutral-500 uppercase tracking-wide">Options</p>
        {[
          { key: "in_stock",   label: "In stock only" },
          { key: "is_organic", label: "Organic only"  },
        ].map(({ key, label }) => (
          <label key={key} className="flex items-center gap-3 cursor-pointer">
            <div
              onClick={() => onChange({ [key]: !(filters as any)[key] || undefined })}
              className={`h-5 w-9 rounded-full transition-colors relative cursor-pointer
                ${(filters as any)[key] ? "bg-brand-600" : "bg-neutral-200"}`}
            >
              <div className={`absolute top-0.5 h-4 w-4 rounded-full bg-white shadow transition-all
                ${(filters as any)[key] ? "left-4" : "left-0.5"}`} />
            </div>
            <span className="text-sm text-neutral-700">{label}</span>
          </label>
        ))}
      </div>

      {/* Clear */}
      <button
        onClick={() => onChange({ category: undefined, min_price: undefined, max_price: undefined, in_stock: undefined, is_organic: undefined })}
        className="btn-md btn-ghost w-full mt-5 text-neutral-500"
      >
        Clear Filters
      </button>
    </motion.aside>
  );
}

// ─── Main Shop Page ───────────────────────────────────────────────────────────

const SORT_OPTIONS = [
  { value: "-created_at", label: "Newest"     },
  { value: "price",       label: "Price: Low" },
  { value: "-price",      label: "Price: High"},
  { value: "-rating",     label: "Top Rated"  },
];

export default function ShopPage() {
  const [filters, setFilters]       = useState<ProductFilters>({ ordering: "-created_at" });
  const [showFilters, setShowFilters] = useState(false);
  const [searchInput, setSearchInput] = useState("");
  const searchTimeout = useRef<NodeJS.Timeout>();

  const { data, isLoading, isError } = useQuery({
    queryKey: ["products", "marketplace", filters],
    queryFn:  () => productApi.listMarketplace(filters),
    keepPreviousData: true,
  } as any);

  const products  = (data as any)?.results ?? [];
  const totalCount = (data as any)?.count ?? 0;

  const updateFilter = useCallback((update: Partial<ProductFilters>) => {
    setFilters((prev) => ({ ...prev, ...update, page: 1 }));
  }, []);

  function handleSearch(value: string) {
    setSearchInput(value);
    clearTimeout(searchTimeout.current);
    searchTimeout.current = setTimeout(() => {
      updateFilter({ search: value || undefined });
    }, 400);
  }

  return (
    <div className="container-app py-8">
      {/* Search + Sort bar */}
      <div className="flex gap-3 mb-6">
        <div className="relative flex-1">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-neutral-400" />
          <input
            value={searchInput}
            onChange={(e) => handleSearch(e.target.value)}
            placeholder="Search fresh produce, farmers…"
            className="input pl-9"
          />
          {searchInput && (
            <button
              onClick={() => { setSearchInput(""); updateFilter({ search: undefined }); }}
              className="absolute right-3 top-1/2 -translate-y-1/2 text-neutral-400 hover:text-neutral-600"
            >
              <X className="h-4 w-4" />
            </button>
          )}
        </div>

        <div className="relative">
          <select
            value={filters.ordering}
            onChange={(e) => updateFilter({ ordering: e.target.value })}
            className="input pr-8 appearance-none cursor-pointer min-w-[140px]"
          >
            {SORT_OPTIONS.map((o) => (
              <option key={o.value} value={o.value}>{o.label}</option>
            ))}
          </select>
          <ChevronDown className="absolute right-3 top-1/2 -translate-y-1/2 h-4 w-4 text-neutral-400 pointer-events-none" />
        </div>

        <button
          onClick={() => setShowFilters(!showFilters)}
          className={`btn-md ${showFilters ? "btn-primary" : "btn-secondary"}`}
        >
          <SlidersHorizontal className="h-4 w-4" />
          <span className="hidden sm:inline">Filters</span>
        </button>
      </div>

      <div className="flex gap-6">
        {/* Filters */}
        <AnimatePresence>
          {showFilters && (
            <FilterPanel
              filters={filters}
              onChange={updateFilter}
              onClose={() => setShowFilters(false)}
            />
          )}
        </AnimatePresence>

        {/* Products */}
        <div className="flex-1 min-w-0">
          {!isLoading && !isError && (
            <p className="text-sm text-neutral-500 mb-4">
              {totalCount.toLocaleString()} {totalCount === 1 ? "product" : "products"} found
            </p>
          )}

          {isLoading ? (
            <ProductGridSkeleton />
          ) : isError ? (
            <div className="card p-12 text-center">
              <p className="text-neutral-500">Failed to load products. Please try again.</p>
            </div>
          ) : products.length === 0 ? (
            <div className="card p-16 text-center">
              <Package className="h-12 w-12 text-neutral-200 mx-auto mb-3" />
              <p className="font-semibold text-neutral-700">No products found</p>
              <p className="text-sm text-neutral-400 mt-1">Try adjusting your search or filters</p>
            </div>
          ) : (
            <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-4 gap-4">
              {products.map((product: Product) => (
                <ProductCard key={product.id} product={product} />
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
