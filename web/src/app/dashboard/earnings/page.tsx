"use client";

/**
 * app/dashboard/earnings/page.tsx
 * Farmer earnings summary + payout history.
 */

import { useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { DollarSign, TrendingUp, Clock, CheckCircle2, AlertCircle } from "lucide-react";
import { AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from "recharts";
import { farmerApi } from "@/lib/api/farmer.api";
import { QK } from "@/lib/query-keys";

export default function FarmerEarningsPage() {
  const { data: statsData, isLoading: statsLoading } = useQuery({
    queryKey: QK.farmer.dashboard(),
    queryFn:  () => farmerApi.getDashboardStats(),
  });

  const { data: payoutsData, isLoading: payoutsLoading } = useQuery({
    queryKey: QK.farmer.payouts(),
    queryFn:  () => farmerApi.getPayouts(),
  });

  const stats   = (statsData as any)?.data ?? {};
  const payouts = (payoutsData as any)?.results ?? [];

  return (
    <div className="container-app py-8">
      <div className="mb-6">
        <h1 className="text-display-md text-neutral-900">Earnings</h1>
        <p className="text-sm text-neutral-500 mt-1">Your revenue and payout history</p>
      </div>

      {/* KPI cards */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-8">
        {[
          {
            label: "Total Revenue",
            value: `$${Number(stats.total_revenue ?? 0).toLocaleString()}`,
            icon: DollarSign,
            color: "bg-brand-50 text-brand-600",
            delay: 0,
          },
          {
            label: "This Month",
            value: `$${Number(stats.this_month_revenue ?? 0).toLocaleString()}`,
            icon: TrendingUp,
            color: "bg-blue-50 text-blue-600",
            delay: 0.05,
          },
          {
            label: "Total Orders",
            value: stats.total_orders ?? 0,
            icon: CheckCircle2,
            color: "bg-success-light text-success",
            delay: 0.1,
          },
        ].map(({ label, value, icon: Icon, color, delay }) => (
          <motion.div
            key={label}
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay }}
            className="card p-6"
          >
            <div className={`h-10 w-10 rounded-xl flex items-center justify-center mb-4 ${color}`}>
              <Icon className="h-5 w-5" />
            </div>
            <p className="text-2xl font-display font-bold text-neutral-900">{value}</p>
            <p className="text-sm text-neutral-500 mt-1">{label}</p>
          </motion.div>
        ))}
      </div>

      {/* Payout history table */}
      <div className="card">
        <div className="px-6 py-4 border-b border-neutral-100">
          <h2 className="font-display font-semibold text-neutral-900">Payout History</h2>
        </div>

        {payoutsLoading ? (
          <div className="p-6 space-y-3">
            {Array.from({ length: 5 }).map((_, i) => (
              <div key={i} className="flex justify-between items-center">
                <div className="skeleton h-4 w-32 rounded" />
                <div className="skeleton h-4 w-20 rounded" />
                <div className="skeleton h-5 w-16 rounded-full" />
              </div>
            ))}
          </div>
        ) : payouts.length === 0 ? (
          <div className="p-12 text-center">
            <DollarSign className="h-10 w-10 text-neutral-300 mx-auto mb-3" />
            <p className="text-neutral-500 text-sm">No payouts recorded yet.</p>
            <p className="text-neutral-400 text-xs mt-1">Payouts are processed after order delivery.</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead className="bg-neutral-50 border-b border-neutral-100">
                <tr>
                  {["Period", "Orders", "Gross", "Commission", "Net Payout", "Status"].map((h) => (
                    <th key={h} className="px-6 py-3 text-left text-xs font-semibold text-neutral-500 uppercase tracking-wide">
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {payouts.map((payout: any, i: number) => (
                  <tr key={payout.id} className="border-b border-neutral-100 hover:bg-neutral-50 transition-colors">
                    <td className="px-6 py-4 text-sm text-neutral-700">
                      {new Date(payout.period_start).toLocaleDateString("en-ZW", { month: "short", year: "numeric" })}
                    </td>
                    <td className="px-6 py-4 text-sm text-neutral-700">{payout.order_count ?? "—"}</td>
                    <td className="px-6 py-4 text-sm text-neutral-700">${Number(payout.gross_amount ?? 0).toFixed(2)}</td>
                    <td className="px-6 py-4 text-sm text-neutral-500">-${Number(payout.commission_amount ?? 0).toFixed(2)}</td>
                    <td className="px-6 py-4 text-sm font-semibold text-brand-700">
                      ${Number(payout.net_amount ?? 0).toFixed(2)}
                    </td>
                    <td className="px-6 py-4">
                      <span className={`badge text-xs font-semibold ${
                        payout.status === "PAID"    ? "badge-success" :
                        payout.status === "PENDING" ? "badge-warning"  : "badge-info"
                      }`}>
                        {payout.status}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
