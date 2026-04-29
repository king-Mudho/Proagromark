"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  AreaChart, Area, BarChart, Bar,
  XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, PieChart, Pie, Cell, Legend,
} from "recharts";
import { motion } from "framer-motion";
import {
  TrendingUp, TrendingDown, Users, ShoppingCart,
  DollarSign, Package, Truck, Clock, AlertTriangle,
  RefreshCw, ArrowUpRight,
} from "lucide-react";
import { adminApi, type DashboardSummary, type LiveKPIs } from "@/lib/api/admin.api";

const BRAND_GREEN = "#16a34a";
const CHART_COLORS = ["#16a34a", "#f59e0b", "#3b82f6", "#8b5cf6", "#ef4444"];

// ─── Period selector ──────────────────────────────────────────────────────────

const PERIODS = [
  { label: "7d",  days: 7  },
  { label: "30d", days: 30 },
  { label: "90d", days: 90 },
];

// ─── KPI Card ─────────────────────────────────────────────────────────────────

function KPICard({
  label, value, icon, color, trend, sub, delay = 0,
}: {
  label:  string;
  value:  string | number;
  icon:   React.ReactNode;
  color:  string;
  trend?: number;
  sub?:   string;
  delay?: number;
}) {
  const trendUp   = trend !== undefined && trend >= 0;
  const trendIcon = trendUp ? <TrendingUp className="h-3.5 w-3.5" /> : <TrendingDown className="h-3.5 w-3.5" />;
  const trendColor = trendUp ? "text-success" : "text-error";

  return (
    <motion.div
      initial={{ opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay }}
      className="card p-6"
    >
      <div className="flex items-start justify-between mb-4">
        <div className={`h-10 w-10 rounded-xl flex items-center justify-center ${color}`}>
          {icon}
        </div>
        {trend !== undefined && (
          <span className={`flex items-center gap-1 text-xs font-medium ${trendColor}`}>
            {trendIcon}
            {Math.abs(trend).toFixed(1)}%
          </span>
        )}
      </div>
      <p className="text-2xl font-display font-bold text-neutral-900">{value}</p>
      <p className="text-sm text-neutral-500 mt-1">{label}</p>
      {sub && <p className="text-xs text-neutral-400 mt-0.5">{sub}</p>}
    </motion.div>
  );
}

// ─── Live KPI row ─────────────────────────────────────────────────────────────

function LiveKPIs({ kpis }: { kpis: LiveKPIs }) {
  return (
    <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3 mb-8">
      {[
        { label: "Today's Orders",    value: kpis.today_orders,          emoji: "🛒", alert: false },
        { label: "Pending Orders",    value: kpis.pending_orders,        emoji: "⏳", alert: kpis.pending_orders > 50 },
        { label: "Active Deliveries", value: kpis.active_deliveries,     emoji: "🚚", alert: false },
        { label: "Pending KYC",       value: kpis.pending_kyc,           emoji: "📋", alert: kpis.pending_kyc > 10 },
        { label: "Failed Payments",   value: kpis.failed_payments_today, emoji: "⚠️", alert: kpis.failed_payments_today > 5 },
        { label: "Online Drivers",    value: kpis.online_drivers,        emoji: "🟢", alert: false },
      ].map((item) => (
        <div
          key={item.label}
          className={`card p-4 ${item.alert ? "border-error-light bg-error-light/20" : ""}`}
        >
          <div className="flex items-center gap-2 mb-1">
            <span>{item.emoji}</span>
            {item.alert && <AlertTriangle className="h-3.5 w-3.5 text-error" />}
          </div>
          <p className={`text-xl font-bold ${item.alert ? "text-error" : "text-neutral-900"}`}>
            {item.value}
          </p>
          <p className="text-xs text-neutral-500 mt-0.5">{item.label}</p>
        </div>
      ))}
    </div>
  );
}

// ─── Revenue Chart ────────────────────────────────────────────────────────────

function RevenueChart({ data }: { data: DashboardSummary["chart_data"] }) {
  return (
    <div className="card p-6">
      <h3 className="font-display font-semibold text-neutral-800 mb-4">Revenue vs Orders</h3>
      <ResponsiveContainer width="100%" height={240}>
        <AreaChart data={data} margin={{ top: 4, right: 16, bottom: 0, left: 0 }}>
          <defs>
            <linearGradient id="revGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%"  stopColor={BRAND_GREEN} stopOpacity={0.15} />
              <stop offset="95%" stopColor={BRAND_GREEN} stopOpacity={0}    />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" stroke="#f5f5f5" />
          <XAxis
            dataKey="date"
            tick={{ fontSize: 11, fill: "#a3a3a3" }}
            tickFormatter={(v) => v.slice(5)}   // MM-DD
            axisLine={false} tickLine={false}
          />
          <YAxis
            yAxisId="revenue"
            tick={{ fontSize: 11, fill: "#a3a3a3" }}
            tickFormatter={(v) => `$${v}`}
            axisLine={false} tickLine={false} width={50}
          />
          <YAxis
            yAxisId="orders"
            orientation="right"
            tick={{ fontSize: 11, fill: "#a3a3a3" }}
            axisLine={false} tickLine={false} width={40}
          />
          <Tooltip
            formatter={(value: number, name: string) =>
              name === "revenue" ? [`$${Number(value).toFixed(2)}`, "Revenue"] : [value, "Orders"]
            }
            labelFormatter={(label) => `Date: ${label}`}
            contentStyle={{ borderRadius: 12, border: "1px solid #e5e5e5", fontSize: 12 }}
          />
          <Area
            yAxisId="revenue"
            type="monotone"
            dataKey="revenue"
            stroke={BRAND_GREEN}
            strokeWidth={2}
            fill="url(#revGrad)"
          />
          <Bar yAxisId="orders" dataKey="orders" fill="#f59e0b" opacity={0.6} radius={[3, 3, 0, 0]} />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}

// ─── KYC Pipeline ─────────────────────────────────────────────────────────────

function KYCPipeline() {
  const { data } = useQuery({
    queryKey: ["admin", "kyc-pipeline"],
    queryFn:  () => adminApi.getKYCPipeline(),
    refetchInterval: 30_000,
  });
  const kycData = (data as any)?.data ?? { pending: 0, approved: 0, rejected: 0 };
  const total   = kycData.pending + kycData.approved + kycData.rejected;

  const pieData = [
    { name: "Approved", value: kycData.approved, color: BRAND_GREEN },
    { name: "Pending",  value: kycData.pending,  color: "#f59e0b"    },
    { name: "Rejected", value: kycData.rejected, color: "#ef4444"    },
  ];

  return (
    <div className="card p-6">
      <h3 className="font-display font-semibold text-neutral-800 mb-4">KYC Pipeline</h3>
      <div className="flex items-center gap-4">
        <ResponsiveContainer width={140} height={140}>
          <PieChart>
            <Pie
              data={pieData}
              cx="50%" cy="50%"
              innerRadius={45} outerRadius={65}
              paddingAngle={3}
              dataKey="value"
            >
              {pieData.map((entry, i) => (
                <Cell key={i} fill={entry.color} />
              ))}
            </Pie>
          </PieChart>
        </ResponsiveContainer>
        <div className="flex-1 space-y-2">
          {pieData.map((item) => (
            <div key={item.name} className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <div className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: item.color }} />
                <span className="text-sm text-neutral-600">{item.name}</span>
              </div>
              <span className="text-sm font-semibold text-neutral-900">
                {item.value}
                <span className="text-xs text-neutral-400 ml-1">
                  ({total > 0 ? Math.round(item.value / total * 100) : 0}%)
                </span>
              </span>
            </div>
          ))}
          <div className="pt-2 border-t border-neutral-100">
            <p className="text-xs text-neutral-400">Total farmers: {total}</p>
          </div>
        </div>
      </div>
    </div>
  );
}

// ─── Top Farmers Table ────────────────────────────────────────────────────────

function TopFarmers({ days }: { days: number }) {
  const { data, isLoading } = useQuery({
    queryKey: ["admin", "top-farmers", days],
    queryFn:  () => adminApi.getTopFarmers(days, 5),
  });
  const farmers = (data as any)?.data ?? [];

  return (
    <div className="card p-6">
      <h3 className="font-display font-semibold text-neutral-800 mb-4">Top Farmers</h3>
      {isLoading ? (
        <div className="space-y-3">
          {Array.from({ length: 5 }).map((_, i) => (
            <div key={i} className="flex items-center gap-3">
              <div className="skeleton h-8 w-8 rounded-full" />
              <div className="flex-1 space-y-1">
                <div className="skeleton h-3.5 w-32 rounded" />
                <div className="skeleton h-3 w-20 rounded" />
              </div>
              <div className="skeleton h-4 w-16 rounded" />
            </div>
          ))}
        </div>
      ) : farmers.length === 0 ? (
        <p className="text-sm text-neutral-400 text-center py-6">No data for this period</p>
      ) : (
        <div className="space-y-3">
          {farmers.map((farmer: any, i: number) => (
            <div key={farmer.id} className="flex items-center gap-3">
              <div className="h-8 w-8 rounded-full bg-brand-100 flex items-center justify-center text-brand-700 text-xs font-bold shrink-0">
                {i + 1}
              </div>
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium text-neutral-900 truncate">
                  {farmer.farm_name || `${farmer["user__first_name"]} ${farmer["user__last_name"]}`}
                </p>
                <p className="text-xs text-neutral-500">
                  {farmer.period_orders} orders · ⭐ {Number(farmer.rating).toFixed(1)}
                </p>
              </div>
              <p className="text-sm font-bold text-brand-700 shrink-0">
                ${Number(farmer.period_revenue || 0).toLocaleString()}
              </p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

// ─── Main Dashboard Page ──────────────────────────────────────────────────────

export default function AdminDashboardPage() {
  const [days, setDays] = useState(30);

  const { data: dashData, isLoading, refetch, isRefetching } = useQuery({
    queryKey: ["admin", "dashboard", days],
    queryFn:  () => adminApi.getDashboard(days),
    refetchInterval: 60_000,
  });

  const { data: liveData } = useQuery({
    queryKey: ["admin", "live-kpis"],
    queryFn:  () => adminApi.getLiveKPIs(),
    refetchInterval: 15_000,
  });

  const summary: DashboardSummary | null = (dashData as any)?.data ?? null;
  const kpis:    LiveKPIs | null         = (liveData as any)?.data ?? null;

  return (
    <div className="container-app py-8">
      {/* Header */}
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-display-md text-neutral-900">Admin Dashboard</h1>
          <p className="text-sm text-neutral-500 mt-1">Platform analytics and management</p>
        </div>
        <div className="flex items-center gap-3">
          {/* Period selector */}
          <div className="flex gap-1 bg-neutral-100 rounded-xl p-1">
            {PERIODS.map(({ label, days: d }) => (
              <button
                key={d}
                onClick={() => setDays(d)}
                className={`px-3 py-1.5 rounded-lg text-sm font-medium transition-all
                  ${days === d ? "bg-white text-neutral-900 shadow-card" : "text-neutral-500 hover:text-neutral-700"}`}
              >
                {label}
              </button>
            ))}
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
      </div>

      {/* Live KPIs */}
      {kpis && <LiveKPIs kpis={kpis} />}

      {/* KPI Cards */}
      {summary && (
        <>
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
            <KPICard
              label="Total Revenue"
              value={`$${Number(summary.total_revenue).toLocaleString()}`}
              icon={<DollarSign className="h-5 w-5 text-brand-700" />}
              color="bg-brand-50"
              trend={summary.revenue_trend_7d}
              sub="vs prior 7 days"
              delay={0}
            />
            <KPICard
              label="Total Orders"
              value={summary.total_orders.toLocaleString()}
              icon={<ShoppingCart className="h-5 w-5 text-amber-600" />}
              color="bg-amber-50"
              sub={`${summary.orders_delivered} delivered`}
              delay={0.05}
            />
            <KPICard
              label="Platform Commission"
              value={`$${Number(summary.platform_commission).toLocaleString()}`}
              icon={<TrendingUp className="h-5 w-5 text-blue-600" />}
              color="bg-blue-50"
              delay={0.1}
            />
            <KPICard
              label="New Users"
              value={summary.new_users.toLocaleString()}
              icon={<Users className="h-5 w-5 text-purple-600" />}
              color="bg-purple-50"
              sub={`${summary.new_farmers} farmers · ${summary.new_customers} customers`}
              delay={0.15}
            />
            <KPICard
              label="Deliveries Completed"
              value={summary.deliveries_completed.toLocaleString()}
              icon={<Truck className="h-5 w-5 text-brand-700" />}
              color="bg-brand-50"
              delay={0.2}
            />
            <KPICard
              label="Payments Confirmed"
              value={summary.payments_confirmed.toLocaleString()}
              icon={<DollarSign className="h-5 w-5 text-emerald-600" />}
              color="bg-emerald-50"
              sub={`${summary.avg_payment_success_rate}% success rate`}
              delay={0.25}
            />
            <KPICard
              label="Failed Payments"
              value={summary.payments_failed.toLocaleString()}
              icon={<AlertTriangle className="h-5 w-5 text-error" />}
              color="bg-error-light"
              delay={0.3}
            />
            <KPICard
              label="Cancelled Orders"
              value={summary.orders_cancelled.toLocaleString()}
              icon={<Package className="h-5 w-5 text-neutral-500" />}
              color="bg-neutral-100"
              delay={0.35}
            />
          </div>

          {/* Charts row */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 mb-8">
            <div className="lg:col-span-2">
              <RevenueChart data={summary.chart_data} />
            </div>
            <KYCPipeline />
          </div>

          {/* Top performers */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <TopFarmers days={days} />

            {/* Quick links */}
            <div className="card p-6">
              <h3 className="font-display font-semibold text-neutral-800 mb-4">Quick Actions</h3>
              <div className="space-y-2">
                {[
                  { label: "Review Pending KYC",   href: "/admin/farmers",   badge: kpis?.pending_kyc  },
                  { label: "Manage Deliveries",     href: "/admin/logistics", badge: kpis?.active_deliveries },
                  { label: "User Management",       href: "/admin/users",     badge: null },
                  { label: "Platform Config",       href: "/admin/config",    badge: null },
                  { label: "Audit Log",             href: "/admin/audit",     badge: null },
                ].map((action) => (
                  <a
                    key={action.href}
                    href={action.href}
                    className="flex items-center justify-between px-4 py-3 rounded-xl hover:bg-neutral-50 border border-neutral-100 transition-colors"
                  >
                    <span className="text-sm font-medium text-neutral-700">{action.label}</span>
                    <div className="flex items-center gap-2">
                      {action.badge != null && action.badge > 0 && (
                        <span className="badge bg-brand-100 text-brand-700 text-2xs">{action.badge}</span>
                      )}
                      <ArrowUpRight className="h-4 w-4 text-neutral-300" />
                    </div>
                  </a>
                ))}
              </div>
            </div>
          </div>
        </>
      )}

      {isLoading && !summary && (
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          {Array.from({ length: 8 }).map((_, i) => (
            <div key={i} className="card p-6">
              <div className="skeleton h-10 w-10 rounded-xl mb-4" />
              <div className="skeleton h-7 w-24 rounded mb-2" />
              <div className="skeleton h-4 w-32 rounded" />
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
