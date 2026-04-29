"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { motion, AnimatePresence } from "framer-motion";
import { Heart, ShoppingCart, Trash2, Package } from "lucide-react";
import Image from "next/image";
import Link from "next/link";
import toast from "react-hot-toast";
import { customerApi } from "@/lib/api/customer.api";

// ─── Skeleton ────────────────────────────────────────────────────────────────

function WishlistSkeleton() {
  return (
    <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-4">
      {Array.from({ length: 8 }).map((_, i) => (
        <div key={i} className="card p-4">
          <div className="skeleton h-40 w-full rounded-xl mb-3" />
          <div className="skeleton h-4 w-3/4 rounded mb-2" />
          <div className="skeleton h-4 w-1/2 rounded" />
        </div>
      ))}
    </div>
  );
}

// ─── Empty state ─────────────────────────────────────────────────────────────

function WishlistEmpty() {
  return (
    <div className="flex flex-col items-center justify-center py-20 text-center">
      <div className="h-16 w-16 rounded-2xl bg-neutral-100 flex items-center justify-center mb-4">
        <Heart className="h-8 w-8 text-neutral-300" />
      </div>
      <h3 className="text-display-sm text-neutral-800 mb-2">Your wishlist is empty</h3>
      <p className="text-neutral-500 text-sm mb-6 max-w-xs">
        Browse the marketplace and save products you love to find them here later.
      </p>
      <Link href="/shop" className="btn-md btn-primary">
        Browse Products
      </Link>
    </div>
  );
}

// ─── Wishlist Item Card ────────────────────────────────────────────────────────

function WishlistCard({ item }: { item: any }) {
  const queryClient = useQueryClient();

  const removeMutation = useMutation({
    mutationFn: () => customerApi.toggleWishlist(item.product.id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["customer", "wishlist"] });
      toast.success("Removed from wishlist.");
    },
  });

  const primaryImage = item.product.images?.find((img: any) => img.is_primary)?.image_url
    || item.product.images?.[0]?.image_url;

  return (
    <motion.div
      layout
      initial={{ opacity: 0, scale: 0.95 }}
      animate={{ opacity: 1, scale: 1 }}
      exit={{ opacity: 0, scale: 0.95 }}
      className="card group"
    >
      {/* Image */}
      <div className="relative h-44 bg-neutral-100 rounded-t-2xl overflow-hidden">
        {primaryImage ? (
          <Image
            src={primaryImage}
            alt={item.product.name}
            fill
            className="object-cover group-hover:scale-105 transition-transform duration-300"
          />
        ) : (
          <div className="h-full flex items-center justify-center">
            <Package className="h-10 w-10 text-neutral-300" />
          </div>
        )}
        <button
          onClick={() => removeMutation.mutate()}
          disabled={removeMutation.isPending}
          className="absolute top-2 right-2 h-8 w-8 rounded-full bg-white shadow-card flex items-center justify-center
                     opacity-0 group-hover:opacity-100 transition-opacity hover:text-error"
        >
          <Trash2 className="h-4 w-4" />
        </button>
      </div>

      {/* Info */}
      <div className="p-4">
        <Link href={`/shop/products/${item.product.id}`}>
          <p className="font-semibold text-neutral-900 text-sm hover:text-brand-600 transition-colors line-clamp-2">
            {item.product.name}
          </p>
        </Link>
        <p className="text-xs text-neutral-500 mt-1">
          {item.product.farmer?.farm_name || "Local Farm"}
        </p>
        <div className="flex items-center justify-between mt-3">
          <span className="text-brand-700 font-bold text-sm">
            ${item.product.price} / {item.product.unit?.toLowerCase()}
          </span>
          <Link
            href={`/shop/products/${item.product.id}`}
            className="h-8 w-8 rounded-lg bg-brand-600 hover:bg-brand-700 flex items-center justify-center
                       text-white transition-colors"
          >
            <ShoppingCart className="h-4 w-4" />
          </Link>
        </div>
      </div>
    </motion.div>
  );
}

// ─── Main Page ────────────────────────────────────────────────────────────────

export default function WishlistPage() {
  const { data, isLoading } = useQuery({
    queryKey: ["customer", "wishlist"],
    queryFn:  () => customerApi.getWishlist(),
  });

  const items: any[] = (data as any)?.data ?? [];

  return (
    <div className="container-app py-8">
      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className="text-display-md text-neutral-900">Wishlist</h1>
          <p className="text-neutral-500 text-sm mt-1">
            {items.length} saved {items.length === 1 ? "product" : "products"}
          </p>
        </div>
        {items.length > 0 && (
          <Link href="/shop" className="btn-md btn-outline">
            Continue Shopping
          </Link>
        )}
      </div>

      {isLoading ? (
        <WishlistSkeleton />
      ) : items.length === 0 ? (
        <WishlistEmpty />
      ) : (
        <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-4">
          <AnimatePresence mode="popLayout">
            {items.map((item: any) => (
              <WishlistCard key={item.id} item={item} />
            ))}
          </AnimatePresence>
        </div>
      )}
    </div>
  );
}
