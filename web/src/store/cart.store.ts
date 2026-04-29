/**
 * store/cart.store.ts
 * Client-side cart state — mirrors server cart, optimistic UI.
 */

"use client";

import { create } from "zustand";
import { devtools } from "zustand/middleware";
import type { Product } from "@/types";

export interface CartItemState {
  id:       string;
  product:  Product;
  quantity: number;
  subtotal: number;
}

interface CartStore {
  items:      CartItemState[];
  total:      number;
  item_count: number;
  isOpen:     boolean;

  setCart:    (data: { items: CartItemState[]; total: number; item_count: number }) => void;
  openCart:   () => void;
  closeCart:  () => void;
  toggleCart: () => void;
  clearLocal: () => void;
}

export const useCartStore = create<CartStore>()(
  devtools(
    (set) => ({
      items:      [],
      total:      0,
      item_count: 0,
      isOpen:     false,

      setCart: ({ items, total, item_count }) =>
        set({ items, total, item_count }, false, "cart/setCart"),

      openCart:   () => set({ isOpen: true  }, false, "cart/open"),
      closeCart:  () => set({ isOpen: false }, false, "cart/close"),
      toggleCart: () => set((s) => ({ isOpen: !s.isOpen }), false, "cart/toggle"),

      clearLocal: () =>
        set({ items: [], total: 0, item_count: 0 }, false, "cart/clearLocal"),
    }),
    { name: "ProagromarkCartStore" }
  )
);
