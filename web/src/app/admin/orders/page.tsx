"use client";

/**
 * app/admin/orders/page.tsx
 * Platform-wide order view for admins.
 */

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Search, Package } from "lucide-react";
import { adminApi } from "@/lib/api/admin.api";
import { QK } from "@/lib/query-keys";
import type { Order, OrderStatus } from "@/types";

const STATUS_COLOR: Record<string, string> = {
  PENDING:    "bg-amber-100 text-amber-700",
  ACCEPTED:   "bg-blue-100 text-blue-700",
  PROCESSING: "bg-purple-100 text-purple-700",
  READY:      "bg-brand-100 text-brand-700",
  DISPATCHED: "bg-indigo-100 text-indigo-700",
  DELIVERED:  "bg-success-light text-success",
  REJECTED:   "bg-error-light text-error",
  CANCELLED:  "bg-neutral-100 text-neutral-500",
};

const STATUS_TABS = [
  "ALL", "PENDING", "ACCEPTED", "PROCESSING", "READY", "DISPATCHED", "DELIVERED", "CANCELLED",
];

export default function AdminOrdersPage() {
  const [status, setStatus] = useState("ALL");
  const [search, setSearch] = useState("");
  const [page,   setPage  ] = useState(1);

  const { data, isLoading } = useQuery({
    queryKey: ["admin", "all-orders", status, search, page],
    queryFn:  () => adminApi.listAllOrders({
      status: status === "ALL" ? undefined : status,
      search: search || undefined,
      page,
    }),
    staleTime: 15_000,
  });

  const orders: Order[] = (data as any)?.results ?? [];
  const totalCount      = (data as any)?.count ?? 0;
  const totalPages      = (data as any)?.total_pages ?? 1;

  return (
    <div className="container-app py-8">
      <div className="mb-6">
        <h1 className="text-display-md text-neutral-900">All Orders</h1>
        <p className="text-sm text-neutral-500 mt-1">{totalCount.toLocaleString()} total orders</p>
      </div>

      {/* Filters */}
      <div className="flex flex-col sm:flex-row gap-4 mb-6">
        <div className="flex gap-1 bg-neutral-100 rounded-xl p-1 overflow-x-auto">
          {STATUS_TABS.map((s) => (
            <button key={s} onClick={() => { setStatus(s); setPage(1); }}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium whitespace-nowrap transition-all
                ${status === s ? "bg-white text-neutral-900 shadow-card" : "text-neutral-500 hover:text-neutral-700"}`}>
              {s}
            </button>
          ))}
        </div>
        <div className="relative max-w-xs">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-neutral-400" />
          <input value={search} onChange={(e) => { setSearch(e.target.value); setPage(1); }}
            placeholder="Reference or customer…" className="input pl-9 text-sm" />
        </div>
      </div>

      {/* Table */}
      <div className="card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead className="bg-neutral-50 border-b border-neutral-100">
              <tr>
                {["Reference", "Customer", "Farmer", "Items", "Total", "Status", "Date"].map((h) => (
                  <th key={h} className="px-4 py-3 text-left text-xs font-semibold text-neutral-500 uppercase tracking-wide">
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {isLoading
                ? Array.from({ length: 8 }).map((_, i) => (
                    <tr key={i} className="border-b border-neutral-100">
                      {Array.from({ length: 7 }).map((_, j) => (
                        <td key={j} className="px-4 py-3"><div className="skeleton h-4 rounded" /></td>
                      ))}
                    </tr>
                  ))
                : orders.length === 0
                ? <tr><td colSpan={7} className="px-4 py-16 text-center text-neutral-400 text-sm">
                    No orders found
                  </td></tr>
                : orders.map((order) => (
                    <tr key={order.id} className="border-b border-neutral-100 hover:bg-neutral-50 transition-colors">
                      <td className="px-4 py-3 text-sm font-mono font-medium text-neutral-800">{order.reference}</td>
                      <td className="px-4 py-3 text-sm text-neutral-700">{order.customer_name}</td>
                      <td className="px-4 py-3 text-sm text-neutral-700">{order.farmer_name}</td>
                      <td className="px-4 py-3 text-sm text-neutral-500">{order.item_count}</td>
                      <td className="px-4 py-3 text-sm font-semibold text-brand-700">${order.total_amount}</td>
                      <td className="px-4 py-3">
                        <span className={`badge text-xs font-semibold ${STATUS_COLOR[order.status] ?? ""}`}>
                          {order.status}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-xs text-neutral-500">
                        {new Date(order.created_at).toLocaleDateString("en-ZW", {
                          day: "numeric", month: "short", year: "numeric",
                        })}
                      </td>
                    </tr>
                  ))}
            </tbody>
          </table>
        </div>

        {totalPages > 1 && (
          <div className="flex items-center justify-between px-4 py-3 border-t border-neutral-100">
            <p className="text-xs text-neutral-500">Page {page} of {totalPages} · {totalCount} orders</p>
            <div className="flex gap-2">
              <button disabled={page === 1} onClick={() => setPage((p) => p - 1)} className="btn-sm btn-secondary disabled:opacity-40">← Prev</button>
              <button disabled={page >= totalPages} onClick={() => setPage((p) => p + 1)} className="btn-sm btn-secondary disabled:opacity-40">Next →</button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
