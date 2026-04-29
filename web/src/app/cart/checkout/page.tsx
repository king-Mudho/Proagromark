"use client";

/**
 * app/cart/checkout/page.tsx
 * Full checkout flow: address select → order preview → place order → redirect to payment.
 */

import { useState } from "react";
import { useRouter } from "next/navigation";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { MapPin, Plus, CheckCircle2, AlertCircle, ArrowLeft, ShoppingBag } from "lucide-react";
import toast from "react-hot-toast";
import Link from "next/link";
import { orderApi } from "@/lib/api/order.api";
import { authApi } from "@/lib/api/auth.api";
import { QK } from "@/lib/query-keys";
import type { UserAddress, Cart } from "@/types";

// ─── Address card ─────────────────────────────────────────────────────────────

function AddressCard({
  address,
  selected,
  onSelect,
}: {
  address: UserAddress;
  selected: boolean;
  onSelect: () => void;
}) {
  return (
    <button
      onClick={onSelect}
      className={`w-full text-left p-4 rounded-xl border-2 transition-all ${
        selected
          ? "border-brand-600 bg-brand-50"
          : "border-neutral-200 bg-white hover:border-brand-300"
      }`}
    >
      <div className="flex items-start gap-3">
        <div className={`mt-0.5 h-5 w-5 rounded-full border-2 flex items-center justify-center shrink-0 ${
          selected ? "border-brand-600 bg-brand-600" : "border-neutral-300"
        }`}>
          {selected && <div className="h-2 w-2 rounded-full bg-white" />}
        </div>
        <div>
          <p className="font-medium text-neutral-900 text-sm">{address.label}</p>
          <p className="text-sm text-neutral-600 mt-0.5">{address.line1}</p>
          {address.line2 && <p className="text-sm text-neutral-600">{address.line2}</p>}
          <p className="text-sm text-neutral-500">{address.city}, {address.province}</p>
          {address.is_default && (
            <span className="badge badge-info text-2xs mt-1.5">Default</span>
          )}
        </div>
      </div>
    </button>
  );
}

// ─── Main page ────────────────────────────────────────────────────────────────

export default function CheckoutPage() {
  const router      = useRouter();
  const queryClient = useQueryClient();
  const [selectedAddressId, setSelectedAddressId] = useState<string | null>(null);
  const [deliveryNotes, setDeliveryNotes]          = useState("");
  const [orderNotes, setOrderNotes]                = useState("");

  // Fetch cart
  const { data: cartData, isLoading: cartLoading } = useQuery({
    queryKey: QK.cart(),
    queryFn:  () => orderApi.getCart(),
  });

  // Fetch saved addresses
  const { data: addressData, isLoading: addrLoading } = useQuery({
    queryKey: QK.auth.addresses(),
    queryFn:  () => authApi.listAddresses(),
  });

  const cart: Cart              = (cartData as any)?.data ?? { items: [], total: "0", item_count: 0 };
  const addresses: UserAddress[] = (addressData as any)?.data ?? [];

  // Auto-select default address
  if (!selectedAddressId && addresses.length > 0) {
    const defaultAddr = addresses.find((a) => a.is_default) ?? addresses[0];
    setSelectedAddressId(defaultAddr.id);
  }

  // Preview totals
  const { data: previewData } = useQuery({
    queryKey: [...QK.cartPreview(), selectedAddressId],
    queryFn:  () => orderApi.previewCart(),
    enabled:  !!selectedAddressId && cart.item_count > 0,
  });

  const preview = (previewData as any)?.data;

  // Place order
  const checkoutMutation = useMutation({
    mutationFn: () =>
      orderApi.checkout({
        delivery_address_id: selectedAddressId!,
        delivery_notes:      deliveryNotes,
        notes:               orderNotes,
      }),
    onSuccess: (res) => {
      const orderId = (res as any)?.data?.id;
      toast.success("Order placed! Proceeding to payment…");
      queryClient.invalidateQueries({ queryKey: QK.cart() });
      queryClient.invalidateQueries({ queryKey: QK.orders.myList() });
      if (orderId) {
        router.push(`/payment?order_id=${orderId}`);
      } else {
        router.push("/orders");
      }
    },
    onError: (err: any) => toast.error(err.message || "Checkout failed. Please try again."),
  });

  // Empty cart guard
  if (!cartLoading && cart.item_count === 0) {
    return (
      <div className="container-app py-20 text-center">
        <ShoppingBag className="h-12 w-12 text-neutral-300 mx-auto mb-4" />
        <h2 className="text-display-sm text-neutral-700 mb-2">Your cart is empty</h2>
        <p className="text-neutral-500 text-sm mb-6">Add products before checking out.</p>
        <Link href="/shop" className="btn-md btn-primary">Browse Marketplace</Link>
      </div>
    );
  }

  return (
    <div className="container-app py-8 max-w-5xl">
      {/* Header */}
      <div className="flex items-center gap-3 mb-8">
        <Link href="/shop"
          className="h-9 w-9 rounded-xl border border-neutral-200 flex items-center justify-center hover:bg-neutral-50 transition-colors">
          <ArrowLeft className="h-4 w-4 text-neutral-500" />
        </Link>
        <h1 className="text-display-md text-neutral-900">Checkout</h1>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-5 gap-8">
        {/* Left — address + notes */}
        <div className="lg:col-span-3 space-y-6">
          {/* Delivery address */}
          <div className="card p-6">
            <div className="flex items-center justify-between mb-4">
              <h2 className="font-display font-semibold text-neutral-900 flex items-center gap-2">
                <MapPin className="h-4 w-4 text-brand-600" /> Delivery Address
              </h2>
              <Link href="/auth/addresses" className="text-sm text-brand-600 hover:text-brand-700 font-medium">
                + Add new
              </Link>
            </div>

            {addrLoading ? (
              <div className="space-y-3">
                {Array.from({ length: 2 }).map((_, i) => (
                  <div key={i} className="skeleton h-24 w-full rounded-xl" />
                ))}
              </div>
            ) : addresses.length === 0 ? (
              <div className="text-center py-8">
                <MapPin className="h-8 w-8 text-neutral-300 mx-auto mb-2" />
                <p className="text-neutral-500 text-sm">No saved addresses.</p>
                <Link href="/auth/addresses" className="btn-sm btn-primary mt-3 inline-flex">
                  Add Address
                </Link>
              </div>
            ) : (
              <div className="space-y-3">
                {addresses.map((addr) => (
                  <AddressCard
                    key={addr.id}
                    address={addr}
                    selected={selectedAddressId === addr.id}
                    onSelect={() => setSelectedAddressId(addr.id)}
                  />
                ))}
              </div>
            )}
          </div>

          {/* Notes */}
          <div className="card p-6 space-y-4">
            <h2 className="font-display font-semibold text-neutral-900">Delivery Notes</h2>
            <div>
              <label className="label">Instructions for driver</label>
              <textarea
                className="input min-h-[80px] resize-none"
                placeholder="e.g. Call on arrival, leave at gate…"
                value={deliveryNotes}
                onChange={(e) => setDeliveryNotes(e.target.value)}
              />
            </div>
            <div>
              <label className="label">Message to farmer (optional)</label>
              <textarea
                className="input min-h-[80px] resize-none"
                placeholder="e.g. Prefer freshly harvested this week…"
                value={orderNotes}
                onChange={(e) => setOrderNotes(e.target.value)}
              />
            </div>
          </div>
        </div>

        {/* Right — order summary */}
        <div className="lg:col-span-2">
          <div className="card p-6 sticky top-6">
            <h2 className="font-display font-semibold text-neutral-900 mb-4">Order Summary</h2>

            {/* Items */}
            <div className="space-y-3 mb-4">
              {cart.items.map((item) => (
                <div key={item.id} className="flex justify-between text-sm">
                  <span className="text-neutral-600 flex-1 pr-2">
                    {item.product.name} × {item.quantity}
                  </span>
                  <span className="font-medium text-neutral-900 shrink-0">${item.subtotal}</span>
                </div>
              ))}
            </div>

            <div className="border-t border-neutral-100 pt-4 space-y-2 text-sm">
              <div className="flex justify-between text-neutral-600">
                <span>Subtotal</span>
                <span>${preview?.gross_amount ?? cart.total}</span>
              </div>
              <div className="flex justify-between text-neutral-600">
                <span>Delivery fee</span>
                <span>${preview?.delivery_fee ?? "—"}</span>
              </div>
              {preview?.discount_amount && Number(preview.discount_amount) > 0 && (
                <div className="flex justify-between text-success">
                  <span>Discount</span>
                  <span>-${preview.discount_amount}</span>
                </div>
              )}
              <div className="flex justify-between font-bold text-neutral-900 text-base pt-2 border-t border-neutral-100">
                <span>Total</span>
                <span className="text-brand-700">${preview?.total_amount ?? cart.total}</span>
              </div>
            </div>

            {/* CTA */}
            <button
              onClick={() => checkoutMutation.mutate()}
              disabled={
                !selectedAddressId ||
                cart.item_count === 0 ||
                checkoutMutation.isPending
              }
              className="btn-lg btn-primary w-full mt-6 gap-2"
            >
              {checkoutMutation.isPending ? (
                <span className="flex items-center gap-2">
                  <span className="h-4 w-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                  Placing Order…
                </span>
              ) : (
                <>
                  <CheckCircle2 className="h-5 w-5" />
                  Place Order
                </>
              )}
            </button>

            {!selectedAddressId && (
              <p className="flex items-center gap-1.5 text-xs text-amber-600 mt-3">
                <AlertCircle className="h-3.5 w-3.5 shrink-0" />
                Please select a delivery address to continue.
              </p>
            )}

            <p className="text-xs text-neutral-400 text-center mt-4">
              You'll choose your payment method on the next screen.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
