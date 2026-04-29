"use client";

import { useEffect } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { X, ShoppingCart, Trash2, Plus, Minus, ArrowRight, Package } from "lucide-react";
import Image from "next/image";
import Link from "next/link";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import toast from "react-hot-toast";
import { useCartStore } from "@/store/cart.store";
import { orderApi } from "@/lib/api/order.api";
import { useAuthStore } from "@/store/auth.store";

// ─── Cart Item Row ─────────────────────────────────────────────────────────────

function CartItem({ item }: { item: any }) {
  const queryClient = useQueryClient();

  const updateMutation = useMutation({
    mutationFn: (qty: number) => orderApi.updateCartItem(item.id, qty),
    onSuccess: (res) => {
      queryClient.invalidateQueries({ queryKey: ["cart"] });
    },
    onError: (err: any) => toast.error(err.message || "Failed to update quantity."),
  });

  const removeMutation = useMutation({
    mutationFn: () => orderApi.removeCartItem(item.id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["cart"] }),
    onError: (err: any) => toast.error(err.message || "Failed to remove item."),
  });

  const primaryImage = item.product?.images?.find((i: any) => i.is_primary)?.image_url;

  return (
    <div className="flex gap-3 py-4 border-b border-neutral-100 last:border-0">
      {/* Image */}
      <div className="h-16 w-16 rounded-xl bg-neutral-100 overflow-hidden shrink-0">
        {primaryImage
          ? <Image src={primaryImage} alt={item.product?.name} width={64} height={64} className="w-full h-full object-cover" />
          : <Package className="h-5 w-5 text-neutral-300 m-5" />}
      </div>

      {/* Details */}
      <div className="flex-1 min-w-0">
        <p className="text-sm font-medium text-neutral-900 line-clamp-1">{item.product?.name}</p>
        <p className="text-xs text-neutral-500 mt-0.5">${item.product?.price}/{item.product?.unit?.toLowerCase()}</p>

        {/* Qty controls */}
        <div className="flex items-center gap-2 mt-2">
          <button
            onClick={() => item.quantity > 1 ? updateMutation.mutate(item.quantity - 1) : removeMutation.mutate()}
            disabled={updateMutation.isPending || removeMutation.isPending}
            className="h-6 w-6 rounded-md bg-neutral-100 hover:bg-neutral-200 flex items-center justify-center text-neutral-600 transition-colors disabled:opacity-50"
          >
            <Minus className="h-3 w-3" />
          </button>
          <span className="text-sm font-medium text-neutral-900 w-6 text-center">
            {item.quantity}
          </span>
          <button
            onClick={() => updateMutation.mutate(item.quantity + 1)}
            disabled={updateMutation.isPending}
            className="h-6 w-6 rounded-md bg-neutral-100 hover:bg-neutral-200 flex items-center justify-center text-neutral-600 transition-colors disabled:opacity-50"
          >
            <Plus className="h-3 w-3" />
          </button>
        </div>
      </div>

      {/* Subtotal + Remove */}
      <div className="flex flex-col items-end justify-between shrink-0">
        <button
          onClick={() => removeMutation.mutate()}
          disabled={removeMutation.isPending}
          className="text-neutral-300 hover:text-error transition-colors"
        >
          <Trash2 className="h-4 w-4" />
        </button>
        <span className="text-sm font-bold text-neutral-900">
          ${Number(item.subtotal).toFixed(2)}
        </span>
      </div>
    </div>
  );
}

// ─── Cart Sidebar ─────────────────────────────────────────────────────────────

export function CartSidebar() {
  const { isOpen, closeCart, setCart } = useCartStore();
  const isCustomer = useAuthStore((s) => s.user?.role === "CUSTOMER");

  const { data } = useQuery({
    queryKey: ["cart"],
    queryFn:  () => orderApi.getCart(),
    enabled:  isCustomer,
    staleTime: 1000 * 30,
  });

  // Sync server cart to store
  useEffect(() => {
    if (data?.data) {
      setCart({
        items:      (data.data as any).items ?? [],
        total:      Number((data.data as any).total ?? 0),
        item_count: (data.data as any).item_count ?? 0,
      });
    }
  }, [data, setCart]);

  const cart  = (data as any)?.data;
  const items = cart?.items ?? [];
  const total = Number(cart?.total ?? 0);

  return (
    <AnimatePresence>
      {isOpen && (
        <>
          {/* Backdrop */}
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={closeCart}
            className="fixed inset-0 bg-black/30 backdrop-blur-sm z-40"
          />

          {/* Drawer */}
          <motion.div
            initial={{ x: "100%" }}
            animate={{ x: 0 }}
            exit={{ x: "100%" }}
            transition={{ type: "spring", stiffness: 300, damping: 30 }}
            className="fixed right-0 top-0 h-full w-full max-w-sm bg-white shadow-modal z-50 flex flex-col"
          >
            {/* Header */}
            <div className="flex items-center justify-between px-5 py-4 border-b border-neutral-100">
              <div className="flex items-center gap-2">
                <ShoppingCart className="h-5 w-5 text-brand-600" />
                <h2 className="font-display font-semibold text-neutral-900">
                  Your Cart {items.length > 0 && <span className="text-brand-600">({items.length})</span>}
                </h2>
              </div>
              <button onClick={closeCart} className="h-8 w-8 rounded-lg hover:bg-neutral-100 flex items-center justify-center transition-colors">
                <X className="h-4 w-4 text-neutral-500" />
              </button>
            </div>

            {/* Items */}
            <div className="flex-1 overflow-y-auto px-5 scrollbar-thin">
              {items.length === 0 ? (
                <div className="flex flex-col items-center justify-center h-full text-center py-12">
                  <ShoppingCart className="h-12 w-12 text-neutral-200 mb-4" />
                  <p className="font-semibold text-neutral-700">Your cart is empty</p>
                  <p className="text-sm text-neutral-400 mt-1">Add fresh produce from the marketplace</p>
                  <Link href="/shop" onClick={closeCart} className="btn-md btn-primary mt-6">
                    Browse Products
                  </Link>
                </div>
              ) : (
                <div className="py-2">
                  {items.map((item: any) => (
                    <CartItem key={item.id} item={item} />
                  ))}
                </div>
              )}
            </div>

            {/* Footer */}
            {items.length > 0 && (
              <div className="px-5 py-4 border-t border-neutral-100 space-y-3">
                <div className="flex items-center justify-between">
                  <span className="text-sm text-neutral-600">Subtotal</span>
                  <span className="font-bold text-neutral-900">${total.toFixed(2)}</span>
                </div>
                <p className="text-xs text-neutral-400">Delivery fee calculated at checkout</p>
                <Link
                  href="/cart/checkout"
                  onClick={closeCart}
                  className="btn-lg btn-primary w-full"
                >
                  Checkout <ArrowRight className="h-4 w-4" />
                </Link>
              </div>
            )}
          </motion.div>
        </>
      )}
    </AnimatePresence>
  );
}
