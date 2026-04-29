"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";
import {
  Package, Clock, CheckCircle2, Truck,
  XCircle, ChevronRight, ShoppingBag,
} from "lucide-react";
import Link from "next/link";
import { orderApi } from "@/lib/api/order.api";
import type { Order, OrderStatus } from "@/types";

const STATUS_CONFIG: Record<string, { label: string; icon: React.ReactNode; color: string; dot: string }> = {
  PENDING:    { label: "Pending",     icon: <Clock       className="h-4 w-4" />, color: "text-amber-600 bg-amber-50",   dot: "bg-amber-500"  },
  ACCEPTED:   { label: "Accepted",   icon: <CheckCircle2 className="h-4 w-4" />, color: "text-blue-600 bg-blue-50",     dot: "bg-blue-500"   },
  PROCESSING: { label: "Processing", icon: <Clock       className="h-4 w-4" />, color: "text-purple-600 bg-purple-50", dot: "bg-purple-500" },
  READY:      { label: "Ready",      icon: <Package     className="h-4 w-4" />, color: "text-brand-600 bg-brand-50",   dot: "bg-brand-500"  },
  DISPATCHED: { label: "Dispatched", icon: <Truck       className="h-4 w-4" />, color: "text-blue-600 bg-blue-50",     dot: "bg-blue-500"   },
  DELIVERED:  { label: "Delivered",  icon: <CheckCircle2 className="h-4 w-4" />, color: "text-success bg-success-light", dot: "bg-success"  },
  REJECTED:   { label: "Rejected",   icon: <XCircle     className="h-4 w-4" />, color: "text-error bg-error-light",    dot: "bg-error"      },
  CANCELLED:  { label: "Cancelled",  icon: <XCircle     className="h-4 w-4" />, color: "text-neutral-500 bg-neutral-100", dot: "bg-neutral-400" },
};

const TABS = [
  { label: "All",       value: "" },
  { label: "Active",    value: "PENDING,ACCEPTED,PROCESSING,READY,DISPATCHED" },
  { label: "Delivered", value: "DELIVERED" },
  { label: "Cancelled", value: "CANCELLED,REJECTED" },
];

function OrderCard({ order }: { order: Order }) {
  const cfg = STATUS_CONFIG[order.status] ?? STATUS_CONFIG.PENDING;

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
    >
      <Link href={`/orders/${order.id}`} className="card-hover flex items-center gap-4 p-4 block">
        {/* Status icon */}
        <div className={`h-10 w-10 rounded-xl flex items-center justify-center shrink-0 ${cfg.color}`}>
          {cfg.icon}
        </div>

        {/* Info */}
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2">
            <p className="font-semibold text-neutral-900 text-sm">{order.reference}</p>
            <span className={`badge text-2xs ${cfg.color}`}>
              <span className={`h-1.5 w-1.5 rounded-full ${cfg.dot}`} />
              {cfg.label}
            </span>
          </div>
          <p className="text-xs text-neutral-500 mt-0.5">
            {order.farmer_name} • {order.item_count} item{order.item_count !== 1 ? "s" : ""}
          </p>
          <p className="text-xs text-neutral-400 mt-0.5">
            {new Date(order.created_at).toLocaleDateString("en-ZW", {
              day: "numeric", month: "short", year: "numeric",
            })}
          </p>
        </div>

        {/* Total + arrow */}
        <div className="flex items-center gap-2 shrink-0">
          <p className="font-bold text-neutral-900 text-sm">
            ${Number(order.total_amount).toFixed(2)}
          </p>
          <ChevronRight className="h-4 w-4 text-neutral-300" />
        </div>
      </Link>
    </motion.div>
  );
}

function OrdersSkeleton() {
  return (
    <div className="space-y-3">
      {Array.from({ length: 5 }).map((_, i) => (
        <div key={i} className="card flex items-center gap-4 p-4">
          <div className="skeleton h-10 w-10 rounded-xl" />
          <div className="flex-1 space-y-2">
            <div className="skeleton h-4 w-40 rounded" />
            <div className="skeleton h-3 w-28 rounded" />
          </div>
          <div className="skeleton h-5 w-16 rounded" />
        </div>
      ))}
    </div>
  );
}

export default function OrdersPage() {
  const [tab, setTab] = useState("");

  const { data, isLoading } = useQuery({
    queryKey: ["orders", "customer", tab],
    queryFn:  () => orderApi.getMyOrders({ status: tab || undefined }),
  });

  const orders: Order[] = (data as any)?.results ?? [];

  return (
    <div className="container-app py-8 max-w-2xl">
      <h1 className="text-display-md text-neutral-900 mb-6">My Orders</h1>

      {/* Tabs */}
      <div className="flex gap-1 bg-neutral-100 rounded-xl p-1 mb-6 overflow-x-auto">
        {TABS.map((t) => (
          <button
            key={t.value}
            onClick={() => setTab(t.value)}
            className={`px-4 py-2 rounded-lg text-sm font-medium whitespace-nowrap transition-all
              ${tab === t.value ? "bg-white text-neutral-900 shadow-card" : "text-neutral-500 hover:text-neutral-700"}`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {isLoading ? (
        <OrdersSkeleton />
      ) : orders.length === 0 ? (
        <div className="card p-16 text-center">
          <ShoppingBag className="h-12 w-12 text-neutral-200 mx-auto mb-4" />
          <p className="font-semibold text-neutral-700">No orders yet</p>
          <p className="text-sm text-neutral-400 mt-1">Start shopping to see your orders here</p>
          <Link href="/shop" className="btn-md btn-primary mt-6 inline-flex">
            Browse Products
          </Link>
        </div>
      ) : (
        <div className="space-y-3">
          {orders.map((order) => <OrderCard key={order.id} order={order} />)}
        </div>
      )}
    </div>
  );
}
