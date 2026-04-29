"use client";

/**
 * app/admin/analytics/page.tsx
 * Deep analytics — top farmers, top products, revenue by province, user growth.
 */

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, LineChart, Line } from "recharts";
import { adminApi } from "@/lib/api/admin.api";
import { QK } from "@/lib/query-keys";

const PERIODS = [{ label: "7d", days: 7 }, { label: "30d", days: 30 }, { label: "90d", days: 90 }];

export default function AdminAnalyticsPage() {
  const [days, setDays] = useState(30);

  const { data: farmersData } = useQuery({
    queryKey: QK.admin.topFarmers(days),
    queryFn:  () => adminApi.getTopFarmers(days, 10),
  });

  const { data: productsData } = useQuery({
    queryKey: QK.admin.topProducts(days),
    queryFn:  () => adminApi.getTopProducts(days),
  });

  const { data: growthData } = useQuery({
    queryKey: QK.admin.userGrowth(days),
    queryFn:  () => adminApi.getUserGrowth(days),
  });

  const { data: chartData } = useQuery({
    queryKey: QK.admin.revenueChart(days),
    queryFn:  () => adminApi.getRevenueChart(days),
  });

  const topFarmers   = (farmersData  as any)?.data ?? [];
  const topProducts  = (productsData as any)?.data ?? [];
  const userGrowth   = (growthData   as any)?.data ?? [];
  const revenueChart = (chartData    as any)?.data ?? [];

  return (
    <div className="container-app py-8">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-display-md text-neutral-900">Analytics</h1>
          <p className="text-sm text-neutral-500 mt-1">Platform performance metrics</p>
        </div>
        <div className="flex gap-1 bg-neutral-100 rounded-xl p-1">
          {PERIODS.map(({ label, days: d }) => (
            <button key={d} onClick={() => setDays(d)}
              className={`px-3 py-1.5 rounded-lg text-sm font-medium transition-all
                ${days === d ? "bg-white text-neutral-900 shadow-card" : "text-neutral-500 hover:text-neutral-700"}`}>
              {label}
            </button>
          ))}
        </div>
      </div>

      <div className="space-y-6">
        {/* Revenue Chart */}
        {revenueChart.length > 0 && (
          <div className="card p-6">
            <h2 className="font-display font-semibold text-neutral-800 mb-4">Daily Revenue</h2>
            <ResponsiveContainer width="100%" height={220}>
              <LineChart data={revenueChart}>
                <CartesianGrid strokeDasharray="3 3" stroke="#f5f5f5" />
                <XAxis dataKey="date" tick={{ fontSize: 11, fill: "#a3a3a3" }}
                  tickFormatter={(v) => v.slice(5)} axisLine={false} tickLine={false} />
                <YAxis tick={{ fontSize: 11, fill: "#a3a3a3" }} tickFormatter={(v) => `$${v}`}
                  axisLine={false} tickLine={false} width={50} />
                <Tooltip contentStyle={{ borderRadius: 10, fontSize: 12 }}
                  formatter={(v: number) => [`$${Number(v).toFixed(2)}`, "Revenue"]} />
                <Line type="monotone" dataKey="revenue" stroke="#16a34a" strokeWidth={2} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        )}

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Top Farmers */}
          <div className="card p-6">
            <h2 className="font-display font-semibold text-neutral-800 mb-4">Top Farmers by Revenue</h2>
            {topFarmers.length === 0 ? (
              <p className="text-neutral-400 text-sm text-center py-8">No data for this period</p>
            ) : (
              <ResponsiveContainer width="100%" height={200}>
                <BarChart data={topFarmers.slice(0, 6)} layout="vertical" margin={{ left: 0, right: 20 }}>
                  <XAxis type="number" tick={{ fontSize: 11 }} tickFormatter={(v) => `$${v}`} axisLine={false} tickLine={false} />
                  <YAxis type="category" dataKey="farm_name" width={90} tick={{ fontSize: 11 }} axisLine={false} tickLine={false} />
                  <Tooltip formatter={(v: number) => [`$${Number(v).toFixed(0)}`, "Revenue"]}
                    contentStyle={{ borderRadius: 10, fontSize: 12 }} />
                  <Bar dataKey="period_revenue" fill="#16a34a" radius={[0, 4, 4, 0]} />
                </BarChart>
              </ResponsiveContainer>
            )}
          </div>

          {/* Top Products */}
          <div className="card p-6">
            <h2 className="font-display font-semibold text-neutral-800 mb-4">Top Products by Sales</h2>
            {topProducts.length === 0 ? (
              <p className="text-neutral-400 text-sm text-center py-8">No data for this period</p>
            ) : (
              <div className="space-y-3">
                {topProducts.slice(0, 6).map((p: any, i: number) => (
                  <div key={p["product__id"] ?? i} className="flex items-center gap-3">
                    <span className="text-sm font-bold text-neutral-400 w-5 shrink-0">{i + 1}</span>
                    <div className="flex-1 min-w-0">
                      <p className="text-sm font-medium text-neutral-800 truncate">{p["product__name"]}</p>
                      <p className="text-xs text-neutral-500">{p.total_sold} {p["product__unit"]?.toLowerCase()} sold</p>
                    </div>
                    <p className="text-sm font-bold text-brand-700 shrink-0">
                      ${Number(p.total_revenue).toFixed(0)}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* User Growth */}
        {userGrowth.length > 0 && (
          <div className="card p-6">
            <h2 className="font-display font-semibold text-neutral-800 mb-4">New User Registrations</h2>
            <ResponsiveContainer width="100%" height={200}>
              <BarChart data={userGrowth}>
                <CartesianGrid strokeDasharray="3 3" stroke="#f5f5f5" />
                <XAxis dataKey="day" tick={{ fontSize: 11, fill: "#a3a3a3" }}
                  tickFormatter={(v) => typeof v === "string" ? v.slice(5) : v}
                  axisLine={false} tickLine={false} />
                <YAxis tick={{ fontSize: 11, fill: "#a3a3a3" }} axisLine={false} tickLine={false} width={30} />
                <Tooltip contentStyle={{ borderRadius: 10, fontSize: 12 }} />
                <Bar dataKey="count" fill="#3b82f6" radius={[3, 3, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </div>
    </div>
  );
}
