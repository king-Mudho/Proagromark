"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import Image from "next/image";
import Link from "next/link";
import { motion, AnimatePresence } from "framer-motion";
import {
  ChevronLeft, ChevronRight, Star, MapPin, Package,
  ShoppingCart, Heart, Share2, Truck, Shield, Leaf,
} from "lucide-react";
import { useParams } from "next/navigation";
import toast from "react-hot-toast";
import { productApi } from "@/lib/api/product.api";
import { orderApi } from "@/lib/api/order.api";
import { useCartStore } from "@/store/cart.store";
import type { Product } from "@/types";

// ─── Image Gallery ────────────────────────────────────────────────────────────

function ImageGallery({ images }: { images: Product["images"] }) {
  const [selected, setSelected] = useState(0);
  const sorted = [...(images ?? [])].sort((a, b) =>
    (b.is_primary ? 1 : 0) - (a.is_primary ? 1 : 0)
  );

  if (!sorted.length) {
    return (
      <div className="h-96 rounded-2xl bg-neutral-100 flex items-center justify-center">
        <Package className="h-16 w-16 text-neutral-300" />
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {/* Main image */}
      <div className="relative h-96 rounded-2xl overflow-hidden bg-neutral-100">
        <AnimatePresence mode="wait">
          <motion.div
            key={selected}
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.2 }}
            className="absolute inset-0"
          >
            <Image
              src={sorted[selected].image_url}
              alt="Product image"
              fill
              className="object-cover"
              priority
            />
          </motion.div>
        </AnimatePresence>

        {sorted.length > 1 && (
          <>
            <button
              onClick={() => setSelected((s) => Math.max(0, s - 1))}
              disabled={selected === 0}
              className="absolute left-3 top-1/2 -translate-y-1/2 h-9 w-9 rounded-full bg-white/80
                         backdrop-blur-sm flex items-center justify-center disabled:opacity-30 shadow-card"
            >
              <ChevronLeft className="h-5 w-5" />
            </button>
            <button
              onClick={() => setSelected((s) => Math.min(sorted.length - 1, s + 1))}
              disabled={selected === sorted.length - 1}
              className="absolute right-3 top-1/2 -translate-y-1/2 h-9 w-9 rounded-full bg-white/80
                         backdrop-blur-sm flex items-center justify-center disabled:opacity-30 shadow-card"
            >
              <ChevronRight className="h-5 w-5" />
            </button>
          </>
        )}
      </div>

      {/* Thumbnails */}
      {sorted.length > 1 && (
        <div className="flex gap-2 overflow-x-auto scrollbar-hide">
          {sorted.map((img, i) => (
            <button
              key={img.id}
              onClick={() => setSelected(i)}
              className={`relative h-16 w-16 rounded-xl overflow-hidden shrink-0 transition-all
                ${selected === i ? "ring-2 ring-brand-500" : "opacity-60 hover:opacity-100"}`}
            >
              <Image src={img.image_url} alt="" fill className="object-cover" />
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

// ─── Product Detail Page ──────────────────────────────────────────────────────

export default function ProductDetailPage() {
  const params    = useParams();
  const productId = params.id as string;
  const { setCart, openCart } = useCartStore();
  const [qty, setQty] = useState(1);

  const { data, isLoading } = useQuery({
    queryKey: ["product", productId],
    queryFn:  () => productApi.getPublicDetail(productId),
  });

  const product: Product | null = (data as any)?.data ?? null;

  if (isLoading) {
    return (
      <div className="container-app py-8">
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-10">
          <div className="skeleton h-96 rounded-2xl" />
          <div className="space-y-4">
            <div className="skeleton h-8 w-3/4 rounded" />
            <div className="skeleton h-6 w-1/2 rounded" />
            <div className="skeleton h-24 w-full rounded" />
            <div className="skeleton h-12 w-full rounded" />
          </div>
        </div>
      </div>
    );
  }

  if (!product) {
    return (
      <div className="container-app py-20 text-center">
        <h2 className="text-display-md text-neutral-700">Product not found</h2>
        <Link href="/shop" className="btn-md btn-primary mt-6 inline-flex">Back to Shop</Link>
      </div>
    );
  }

  const minQty    = product.minimum_order_quantity ?? 1;
  const maxQty    = product.stock_quantity;
  const available = product.status === "ACTIVE" && maxQty > 0;

  function handleAddToCart(productToAdd: Product) {
    orderApi.addToCart(productToAdd.id, qty)
      .then((res) => {
        setCart({
          items: res.data.items.map((item) => ({
            ...item,
            subtotal: Number(item.subtotal),
          })),
          total: Number(res.data.total),
          item_count: res.data.item_count,
        });
        openCart();
        toast.success("Added to cart.");
      })
      .catch((err) => toast.error(err.message || "Could not add this product."));
  }

  return (
    <div className="container-app py-8">
      {/* Breadcrumb */}
      <nav className="flex items-center gap-2 text-sm text-neutral-400 mb-6">
        <Link href="/shop" className="hover:text-brand-600 transition-colors">Shop</Link>
        <span>/</span>
        <Link href={`/shop?category=${product.category?.slug}`} className="hover:text-brand-600 transition-colors">
          {product.category?.name}
        </Link>
        <span>/</span>
        <span className="text-neutral-700 truncate max-w-xs">{product.name}</span>
      </nav>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-10">
        {/* Left — Images */}
        <motion.div initial={{ opacity: 0, x: -12 }} animate={{ opacity: 1, x: 0 }}>
          <ImageGallery images={product.images} />
        </motion.div>

        {/* Right — Info */}
        <motion.div
          initial={{ opacity: 0, x: 12 }}
          animate={{ opacity: 1, x: 0 }}
          className="space-y-5"
        >
          {/* Badges */}
          <div className="flex flex-wrap gap-2">
            {product.is_organic && (
              <span className="badge badge-success gap-1"><Leaf className="h-3 w-3" /> Organic</span>
            )}
            {product.status === "OUT_OF_STOCK" && (
              <span className="badge badge-neutral">Out of Stock</span>
            )}
          </div>

          {/* Name */}
          <h1 className="text-display-md text-neutral-900">{product.name}</h1>

          {/* Rating */}
          {Number(product.review_count) > 0 && (
            <div className="flex items-center gap-2">
              <div className="flex">
                {[1,2,3,4,5].map((s) => (
                  <Star
                    key={s}
                    className={`h-4 w-4 ${s <= Math.round(Number(product.rating)) ? "text-amber-400 fill-current" : "text-neutral-200"}`}
                  />
                ))}
              </div>
              <span className="text-sm text-neutral-600">{Number(product.rating).toFixed(1)}</span>
              <span className="text-sm text-neutral-400">({product.review_count} reviews)</span>
            </div>
          )}

          {/* Price */}
          <div className="flex items-baseline gap-2">
            <span className="text-3xl font-display font-bold text-brand-700">
              ${product.price}
            </span>
            <span className="text-neutral-500">/ {product.unit?.toLowerCase()}</span>
          </div>

          {/* Farmer */}
          {product.farmer && (
            <Link
              href={`/farmers/${product.farmer.id}`}
              className="flex items-center gap-3 p-3 rounded-xl bg-neutral-50 hover:bg-brand-50 transition-colors"
            >
              <div className="h-10 w-10 rounded-full bg-brand-100 flex items-center justify-center">
                <span className="text-lg">🌾</span>
              </div>
              <div>
                <p className="text-sm font-semibold text-neutral-900">
                  {product.farmer.farm_name || product.farmer.user?.full_name}
                </p>
                {product.farmer.farm_location && (
                  <p className="text-xs text-neutral-400 flex items-center gap-1">
                    <MapPin className="h-3 w-3" />
                    {product.farmer.farm_location}
                  </p>
                )}
              </div>
            </Link>
          )}

          {/* Description */}
          {product.description && (
            <div>
              <p className="text-sm font-medium text-neutral-700 mb-1">Description</p>
              <p className="text-sm text-neutral-600 leading-relaxed">{product.description}</p>
            </div>
          )}

          {/* Quantity + Add to cart */}
          {available && (
            <div className="space-y-3">
              <div className="flex items-center gap-3">
                <p className="text-sm font-medium text-neutral-700">Quantity ({product.unit?.toLowerCase()})</p>
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => setQty((q) => Math.max(minQty, q - 1))}
                    disabled={qty <= minQty}
                    className="h-8 w-8 rounded-lg border border-neutral-200 flex items-center justify-center
                               text-neutral-600 hover:border-brand-300 disabled:opacity-40 transition-colors"
                  >
                    -
                  </button>
                  <span className="w-10 text-center font-semibold text-neutral-900">{qty}</span>
                  <button
                    onClick={() => setQty((q) => Math.min(maxQty, q + 1))}
                    disabled={qty >= maxQty}
                    className="h-8 w-8 rounded-lg border border-neutral-200 flex items-center justify-center
                               text-neutral-600 hover:border-brand-300 disabled:opacity-40 transition-colors"
                  >
                    +
                  </button>
                </div>
                <span className="text-xs text-neutral-400">{maxQty} available</span>
              </div>

              {minQty > 1 && (
                <p className="text-xs text-amber-600 bg-amber-50 rounded-lg px-3 py-1.5">
                  Minimum order: {minQty} {product.unit?.toLowerCase()}
                </p>
              )}

              <button onClick={() => handleAddToCart(product)} className="btn-lg btn-primary w-full">
                <ShoppingCart className="h-5 w-5" />
                Add to Cart — ${(Number(product.price) * qty).toFixed(2)}
              </button>
            </div>
          )}

          {/* Trust badges */}
          <div className="grid grid-cols-2 gap-3 pt-2">
            {[
              { icon: <Truck className="h-4 w-4 text-brand-600" />, label: "Fast Delivery", sub: "Same-day available" },
              { icon: <Shield className="h-4 w-4 text-brand-600" />, label: "Quality Guaranteed", sub: "100% satisfaction" },
            ].map((b) => (
              <div key={b.label} className="flex items-start gap-2 p-3 rounded-xl bg-neutral-50">
                {b.icon}
                <div>
                  <p className="text-xs font-semibold text-neutral-800">{b.label}</p>
                  <p className="text-xs text-neutral-400">{b.sub}</p>
                </div>
              </div>
            ))}
          </div>
        </motion.div>
      </div>
    </div>
  );
}
