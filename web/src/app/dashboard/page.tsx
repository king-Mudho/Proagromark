"use client";

import { useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";
import {
  Package, ShoppingCart, TrendingUp, DollarSign,
  Star, AlertCircle, CheckCircle2, Clock, ArrowUpRight,
} from "lucide-react";
import { farmerApi } from "@/lib/api/farmer.api";
import type { FarmerDashboardStats } from "@/types";
import Link from "next/link";

function StatCardSkeleton() {
  return (
    <div className="card p-6">
      <div className="skeleton h-4 w-24 mb-3 rounded" />
      <div className="skeleton h-8 w-32 rounded" />
    </div>
  );
}

function KYCBanner({ status, reason }: { status: string; reason?: string }) {
  if (status === "APPROVED") return null;

  const configs: Record<string, {
    icon: React.ReactNode; color: string; title: string; body: string;
    cta: { label: string; href: string } | null;
  }> = {
    PENDING: {
      icon:  <Clock className="h-5 w-5" />,
      color: "bg-warning-light border-warning text-warning-dark",
      title: "KYC Under Review",
      body:  "Your documents are being reviewed. You cannot list products until approved.",
      cta:   null,
    },
    REJECTED: {
      icon:  <AlertCircle className="h-5 w-5" />,
      color: "bg-error-light border-red-300 text-error-dark",
      title: "KYC Rejected",
      body:  reason || "Your submission was rejected. Please resubmit with valid documents.",
      cta:   { label: "Resubmit KYC", href: "/dashboard/kyc" },
    },
  };

  const cfg = configs[status] ?? {
    icon:  <AlertCircle className="h-5 w-5" />,
    color: "bg-info-light border-blue-200 text-info-dark",
    title: "Complete Your KYC",
    body:  "Upload your ID documents to start selling on Proagromark.",
    cta:   { label: "Submit KYC", href: "/dashboard/kyc" },
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: -8 }}
      animate={{ opacity: 1, y: 0 }}
      className={`flex items-start gap-3 rounded-2xl border p-4 mb-6 ${cfg.color}`}
    >
      {cfg.icon}
      <div className="flex-1 min-w-0">
        <p className="font-semibold text-sm">{cfg.title}</p>
        <p className="text-sm mt-0.5 opacity-80">{cfg.body}</p>
      </div>
      {cfg.cta && (
        <Link href={cfg.cta.href} className="text-sm font-semibold underline underline-offset-2 shrink-0">
          {cfg.cta.label}
        </Link>
      )}
    </motion.div>
  );
}

function StatCard({
  label, value, icon, color, trend, delay = 0,
}: {
  label: string; value: string | number;
  icon: React.ReactNode; color: string;
  trend?: string; delay?: number;
}) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.35, delay }}
      className="card p-6 hover:shadow-card-hover transition-shadow"
    >
      <div className="flex items-start justify-between mb-4">
        <div className={`h-10 w-10 rounded-xl flex items-center justify-center ${color}`}>
          {icon}
        </div>
        {trend && (
          <span className="flex items-center gap-1 text-xs font-medium text-success">
            <ArrowUpRight className="h-3 w-3" />{trend}
          </span>
        )}
      </div>
      <p className="text-2xl font-display font-bold text-neutral-900">{value}</p>
      <p className="text-sm text-neutral-500 mt-1">{label}</p>
    </motion.div>
  );
}

export default function DashboardPage() {
  const { data, isLoading, isError } = useQuery({
    queryKey: ["farmer", "dashboard"],
    queryFn:  () => farmerApi.getDashboardStats(),
  });

  const stats: FarmerDashboardStats | null = (data as any)?.data ?? null;

  return (
    <div className="container-app py-8">
      <div className="mb-8">
        <h1 className="text-display-md text-neutral-900">Dashboard</h1>
        <p className="text-neutral-500 text-sm mt-1">Your farm performance at a glance</p>
      </div>

      {stats && <KYCBanner status={stats.kyc_status} />}

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
        {isLoading
          ? Array.from({ length: 8 }).map((_, i) => <StatCardSkeleton key={i} />)
          : isError
          ? <div className="col-span-4 card p-6 text-center text-neutral-500">Failed to load. Refresh the page.</div>
          : stats
          ? <>
              <StatCard label="Active Products"   value={stats.active_products}   icon={<Package    className="h-5 w-5 text-brand-600"  />} color="bg-brand-50"       delay={0}    />
              <StatCard label="Pending Orders"    value={stats.pending_orders}    icon={<ShoppingCart className="h-5 w-5 text-amber-600" />} color="bg-amber-50"       delay={0.05} />
              <StatCard label="Total Revenue"     value={`$${Number(stats.total_revenue).toLocaleString()}`}
                        icon={<DollarSign className="h-5 w-5 text-emerald-600" />} color="bg-emerald-50"
                        trend={`+$${Number(stats.this_month_revenue).toLocaleString()} this month`} delay={0.1} />
              <StatCard label="This Month"    value={`$${Number(stats.this_month_revenue).toLocaleString()}`}
                        icon={<TrendingUp  className="h-5 w-5 text-blue-600"    />} color="bg-blue-50"       delay={0.15} />
              <StatCard label="Total Orders"      value={stats.total_orders}      icon={<ShoppingCart className="h-5 w-5 text-brand-600" />} color="bg-brand-50"       delay={0.2}  />
              <StatCard label="Products Listed" value={stats.total_products} icon={<TrendingUp className="h-5 w-5 text-amber-600" />} color="bg-amber-50"       delay={0.25} />
              <StatCard label="Average Rating"    value={`${Number(stats.rating).toFixed(1)} ★`}
                        icon={<Star className="h-5 w-5 text-yellow-500" />} color="bg-yellow-50"             delay={0.3}  />
              <StatCard label="Total Reviews"     value={stats.rating_count}      icon={<CheckCircle2 className="h-5 w-5 text-emerald-600" />} color="bg-emerald-50"  delay={0.35} />
            </>
          : null}
      </div>

      {/* Quick links */}
      <h2 className="text-display-sm text-neutral-800 mb-4">Quick Actions</h2>
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {[
          { label: "Manage Products",    href: "/dashboard/products", desc: "Add, edit, or archive listings",      emoji: "🌾" },
          { label: "View Orders",        href: "/dashboard/orders",   desc: "Process and track customer orders",   emoji: "📦" },
          { label: "Earnings & Payouts", href: "/dashboard/payouts",  desc: "Track revenue and request payouts",   emoji: "💰" },
        ].map((action, i) => (
          <motion.div
            key={action.href}
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.45 + i * 0.05 }}
          >
            <Link href={action.href} className="card-hover p-5 flex items-start gap-4 block">
              <span className="text-2xl">{action.emoji}</span>
              <div className="flex-1">
                <p className="font-semibold text-neutral-900 text-sm">{action.label}</p>
                <p className="text-xs text-neutral-500 mt-0.5">{action.desc}</p>
              </div>
              <ArrowUpRight className="h-4 w-4 text-neutral-300 mt-0.5 shrink-0" />
            </Link>
          </motion.div>
        ))}
      </div>
    </div>
  );
}
