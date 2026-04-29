"use client";

/**
 * app/dashboard/orders/page.tsx
 * Farmer view of incoming orders — accept, reject, update status.
 */

import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { motion } from "framer-motion";
import {
  Clock, CheckCircle2, XCircle, Package,
  Truck, ChevronRight, AlertCircle, RefreshCw,
} from "lucide-react";
import toast from "react-hot-toast";
import { farmerApi } from "@/lib/api/farmer.api";
import { QK } from "@/lib/query-keys";
import type { Order, OrderStatus } from "@/types";

const STATUS_TABS: { label: string; value: string | undefined }[] = [
  { label: "All",        value: undefined      },
  { label: "Pending",    value: "PENDING"      },
  { label: "Accepted",   value: "ACCEPTED"     },
  { label: "Processing", value: "PROCESSING"   },
  { label: "Ready",      value: "READY"        },
  { label: "Dispatched", value: "DISPATCHED"   },
  { label: "Delivered",  value: "DELIVERED"    },
];

const STATUS_STYLE: Record<string, string> = {
  PENDING:    "bg-amber-50 text-amber-700 border-amber-200",
  ACCEPTED:   "bg-blue-50 text-blue-700 border-blue-200",
  PROCESSING: "bg-purple-50 text-purple-700 border-purple-200",
  READY:      "bg-brand-50 text-brand-700 border-brand-200",
  DISPATCHED: "bg-indigo-50 text-indigo-700 border-indigo-200",
  DELIVERED:  "bg-success-light text-success border-success-light",
  REJECTED:   "bg-error-light text-error border-error-light",
  CANCELLED:  "bg-neutral-100 text-neutral-500 border-neutral-200",
};

const NEXT_ACTIONS: Record<string, { label: string; status: string; variant: "primary" | "danger" | "secondary" }[]> = {
  PENDING:    [
    { label: "Accept",  status: "ACCEPTED",   variant: "primary" },
    { label: "Reject",  status: "REJECTED",   variant: "danger"  },
  ],
  ACCEPTED:   [{ label: "Start Processing", status: "PROCESSING", variant: "primary" }],
  PROCESSING: [{ label: "Mark Ready",       status: "READY",      variant: "primary" }],
  READY:      [{ label: "Hand to Driver",   status: "DISPATCHED", variant: "primary" }],
};

function OrderCard({ order, onAction }: { order: Order; onAction: (orderId: string, status: string) => void }) {
  const actions = NEXT_ACTIONS[order.status] ?? [];

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      className="card p-5"
    >
      <div className="flex items-start justify-between gap-4 mb-3">
        <div>
          <p className="font-display font-semibold text-neutral-900">{order.reference}</p>
          <p className="text-sm text-neutral-500 mt-0.5">
            {order.customer_name} · {new Date(order.created_at).toLocaleDateString("en-ZW", {
              day: "numeric", month: "short", hour: "2-digit", minute: "2-digit",
            })}
          </p>
        </div>
        <span className={`badge border text-xs font-semibold ${STATUS_STYLE[order.status] ?? ""}`}>
          {order.status}
        </span>
      </div>

      {/* Items */}
      <div className="space-y-1.5 mb-4">
        {order.items?.slice(0, 3).map((item) => (
          <div key={item.id} className="flex items-center justify-between text-sm">
            <span className="text-neutral-600">{item.product_name} × {item.quantity} {item.unit}</span>
            <span className="font-medium text-neutral-900">${item.subtotal}</span>
          </div>
        ))}
        {(order.items?.length ?? 0) > 3 && (
          <p className="text-xs text-neutral-400">+{order.items.length - 3} more items</p>
        )}
      </div>

      {/* Footer */}
      <div className="flex items-center justify-between pt-3 border-t border-neutral-100">
        <p className="text-sm font-bold text-neutral-900">
          Total: <span className="text-brand-600">${order.total_amount}</span>
        </p>
        <div className="flex items-center gap-2">
          {actions.map((action) => (
            <button
              key={action.status}
              onClick={() => onAction(order.id, action.status)}
              className={`btn-sm ${
                action.variant === "primary" ? "btn-primary" :
                action.variant === "danger"  ? "btn-danger"  : "btn-secondary"
              }`}
            >
              {action.label}
            </button>
          ))}
          <button className="btn-sm btn-secondary gap-1">
            View <ChevronRight className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>
    </motion.div>
  );
}

export default function FarmerOrdersPage() {
  const queryClient              = useQueryClient();
  const [tab, setTab]            = useState<string | undefined>(undefined);

  const { data, isLoading, refetch, isRefetching } = useQuery({
    queryKey: QK.orders.farmerList({ status: tab }),
    queryFn:  () => farmerApi.getFarmerOrders({ status: tab }),
    refetchInterval: 30_000,
  });

  const orders: Order[] = (data as any)?.results ?? [];

  const statusMutation = useMutation({
    mutationFn: ({ orderId, status }: { orderId: string; status: string }) =>
      farmerApi.updateOrderStatus(orderId, status),
    onSuccess: (_data, { status }) => {
      toast.success(`Order marked as ${status.toLowerCase()}.`);
      queryClient.invalidateQueries({ queryKey: QK.orders.farmerList() });
    },
    onError: (err: any) => toast.error(err.message || "Failed to update order status."),
  });

  return (
    <div className="container-app py-8">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-display-md text-neutral-900">Incoming Orders</h1>
          <p className="text-sm text-neutral-500 mt-1">
            {orders.length} order{orders.length !== 1 ? "s" : ""}
            {tab ? ` · ${tab}` : ""}
          </p>
        </div>
        <button
          onClick={() => refetch()}
          disabled={isRefetching}
          className="btn-md btn-secondary gap-2"
        >
          <RefreshCw className={`h-4 w-4 ${isRefetching ? "animate-spin" : ""}`} />
          Refresh
        </button>
      </div>

      {/* Status tabs */}
      <div className="flex gap-1 bg-neutral-100 rounded-xl p-1 mb-6 overflow-x-auto">
        {STATUS_TABS.map(({ label, value }) => (
          <button
            key={label}
            onClick={() => setTab(value)}
            className={`px-3 py-1.5 rounded-lg text-sm font-medium whitespace-nowrap transition-all
              ${tab === value
                ? "bg-white text-neutral-900 shadow-card"
                : "text-neutral-500 hover:text-neutral-700"}`}
          >
            {label}
          </button>
        ))}
      </div>

      {/* Orders */}
      {isLoading ? (
        <div className="space-y-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <div key={i} className="card p-5 space-y-3">
              <div className="skeleton h-5 w-40 rounded" />
              <div className="skeleton h-4 w-56 rounded" />
              <div className="skeleton h-4 w-full rounded" />
            </div>
          ))}
        </div>
      ) : orders.length === 0 ? (
        <div className="card p-12 text-center">
          <Package className="h-10 w-10 text-neutral-300 mx-auto mb-3" />
          <h3 className="font-display font-semibold text-neutral-600 mb-1">No orders yet</h3>
          <p className="text-sm text-neutral-400">
            {tab ? `No ${tab.toLowerCase()} orders at the moment.` : "Orders will appear here once customers start buying."}
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {orders.map((order) => (
            <OrderCard
              key={order.id}
              order={order}
              onAction={(orderId, status) => statusMutation.mutate({ orderId, status })}
            />
          ))}
        </div>
      )}
    </div>
  );
}
