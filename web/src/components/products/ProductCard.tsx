"use client";

import Image from "next/image";
import Link from "next/link";
import { useState } from "react";
import { motion } from "framer-motion";
import { Heart, Package, Star, ShoppingCart } from "lucide-react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import toast from "react-hot-toast";
import { customerApi } from "@/lib/api/customer.api";
import { useAuthStore } from "@/store/auth.store";
import type { Product } from "@/types";

interface ProductCardProps {
  product:       Product;
  isWishlisted?: boolean;
  showFarmer?:   boolean;
  onAddToCart?:  (product: Product) => void;
  delay?:        number;
}

export function ProductCard({
  product,
  isWishlisted = false,
  showFarmer   = true,
  onAddToCart,
  delay = 0,
}: ProductCardProps) {
  const { isAuthenticated, user } = useAuthStore();
  const queryClient = useQueryClient();
  const [wishlisted, setWishlisted] = useState(isWishlisted);

  const primaryImage = product.images?.find((i) => i.is_primary)?.image_url
    ?? product.images?.[0]?.image_url
    ?? product.primary_image?.image_url;

  const wishlistMutation = useMutation({
    mutationFn: () => customerApi.toggleWishlist(product.id),
    onMutate:   () => setWishlisted((w) => !w),
    onSuccess:  () => queryClient.invalidateQueries({ queryKey: ["customer", "wishlist"] }),
    onError:    () => {
      setWishlisted((w) => !w);
      toast.error("Failed to update wishlist.");
    },
  });

  function handleWishlist(e: React.MouseEvent) {
    e.preventDefault();
    if (!isAuthenticated || user?.role !== "CUSTOMER") {
      toast.error("Sign in as a customer to save products.");
      return;
    }
    wishlistMutation.mutate();
  }

  function handleAddToCart(e: React.MouseEvent) {
    e.preventDefault();
    onAddToCart?.(product);
  }

  const hasDiscount = Number(product.discount_percent ?? 0) > 0;

  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3, delay }}
    >
      <Link href={`/shop/products/${product.id}`} className="block group">
        <div className="card overflow-hidden hover:shadow-card-hover transition-all duration-200 hover:-translate-y-0.5">
          {/* Image */}
          <div className="relative h-48 bg-neutral-100 overflow-hidden">
            {primaryImage ? (
              <Image
                src={primaryImage}
                alt={product.name}
                fill
                className="object-cover group-hover:scale-105 transition-transform duration-500"
                sizes="(max-width: 768px) 50vw, (max-width: 1200px) 33vw, 25vw"
              />
            ) : (
              <div className="h-full flex items-center justify-center">
                <Package className="h-12 w-12 text-neutral-200" />
              </div>
            )}

            {/* Badges */}
            <div className="absolute top-2 left-2 flex flex-col gap-1">
              {product.is_organic && (
                <span className="badge bg-emerald-100 text-emerald-700 text-2xs">🌿 Organic</span>
              )}
              {hasDiscount && (
                <span className="badge bg-amber-100 text-amber-700 text-2xs">
                  Bulk Discount
                </span>
              )}
              {product.status === "OUT_OF_STOCK" && (
                <span className="badge bg-neutral-200 text-neutral-600 text-2xs">Out of Stock</span>
              )}
            </div>

            {/* Wishlist button */}
            {isAuthenticated && user?.role === "CUSTOMER" && (
              <button
                onClick={handleWishlist}
                className={`absolute top-2 right-2 h-8 w-8 rounded-full flex items-center justify-center
                           transition-all shadow-card
                           ${wishlisted
                             ? "bg-red-500 text-white"
                             : "bg-white text-neutral-400 opacity-0 group-hover:opacity-100 hover:text-red-400"}`}
              >
                <Heart className={`h-4 w-4 ${wishlisted ? "fill-current" : ""}`} />
              </button>
            )}
          </div>

          {/* Content */}
          <div className="p-4">
            {showFarmer && (
              <p className="text-xs text-neutral-400 mb-1 truncate">
                {product.farmer?.farm_name || "Local Farm"}
              </p>
            )}

            <h3 className="font-semibold text-neutral-900 text-sm line-clamp-2 leading-snug mb-2">
              {product.name}
            </h3>

            {/* Rating */}
            {Number(product.review_count) > 0 && (
              <div className="flex items-center gap-1 mb-2">
                <Star className="h-3 w-3 text-amber-400 fill-current" />
                <span className="text-xs text-neutral-600">
                  {Number(product.rating).toFixed(1)}
                </span>
                <span className="text-xs text-neutral-400">
                  ({product.review_count})
                </span>
              </div>
            )}

            {/* Price + Cart */}
            <div className="flex items-center justify-between">
              <div>
                <span className="font-bold text-brand-700 text-base">
                  ${product.price}
                </span>
                <span className="text-xs text-neutral-400 ml-1">
                  / {product.unit?.toLowerCase()}
                </span>
              </div>

              {onAddToCart && product.status === "ACTIVE" && (
                <button
                  onClick={handleAddToCart}
                  className="h-8 w-8 rounded-lg bg-brand-600 hover:bg-brand-700 active:bg-brand-800
                             flex items-center justify-center text-white transition-colors"
                >
                  <ShoppingCart className="h-4 w-4" />
                </button>
              )}
            </div>
          </div>
        </div>
      </Link>
    </motion.div>
  );
}

// ─── Skeleton ─────────────────────────────────────────────────────────────────

export function ProductCardSkeleton() {
  return (
    <div className="card overflow-hidden">
      <div className="skeleton h-48 w-full rounded-none" />
      <div className="p-4 space-y-2">
        <div className="skeleton h-3 w-20 rounded" />
        <div className="skeleton h-4 w-full rounded" />
        <div className="skeleton h-4 w-2/3 rounded" />
        <div className="skeleton h-5 w-24 rounded" />
      </div>
    </div>
  );
}
