"use client";

/**
 * app/dashboard/layout.tsx
 * Farmer dashboard shell with sidebar nav.
 * Enforces FARMER role — redirects others to their home.
 */

import { useEffect } from "react";
import { useRouter, usePathname } from "next/navigation";
import Link from "next/link";
import { motion } from "framer-motion";
import {
  LayoutDashboard, Package, ShoppingCart, DollarSign,
  Star, FileCheck, Leaf, LogOut, Bell, User, ChevronRight,
  AlertCircle,
} from "lucide-react";
import { useAuthStore, selectUserRole, selectIsAuthenticated } from "@/store/auth.store";
import { NotificationBell } from "@/components/notifications/NotificationBell";

const NAV_ITEMS = [
  { href: "/dashboard",              icon: LayoutDashboard, label: "Dashboard"  },
  { href: "/dashboard/products",     icon: Package,         label: "Products"   },
  { href: "/dashboard/orders",       icon: ShoppingCart,    label: "Orders"     },
  { href: "/dashboard/kyc",          icon: FileCheck,       label: "KYC Status" },
  { href: "/dashboard/earnings",     icon: DollarSign,      label: "Earnings"   },
];

function NavItem({ href, icon: Icon, label }: { href: string; icon: React.ElementType; label: string }) {
  const pathname = usePathname();
  const isActive = pathname === href || (href !== "/dashboard" && pathname.startsWith(href));

  return (
    <Link
      href={href}
      className={`flex items-center gap-3 px-4 py-2.5 rounded-xl text-sm font-medium transition-all group
        ${isActive
          ? "bg-brand-600 text-white shadow-sm"
          : "text-neutral-600 hover:bg-neutral-100 hover:text-neutral-900"}`}
    >
      <Icon className={`h-4 w-4 shrink-0 ${isActive ? "text-white" : "text-neutral-400 group-hover:text-neutral-600"}`} />
      {label}
      {isActive && <ChevronRight className="h-3.5 w-3.5 ml-auto text-white/70" />}
    </Link>
  );
}

export default function DashboardLayout({ children }: { children: React.ReactNode }) {
  const router         = useRouter();
  const role           = useAuthStore(selectUserRole);
  const isAuthenticated = useAuthStore(selectIsAuthenticated);
  const isHydrated     = useAuthStore((s) => s.isHydrated);
  const user           = useAuthStore((s) => s.user);
  const { logout }     = useAuthStore();

  useEffect(() => {
    if (!isHydrated) return;
    if (!isAuthenticated) { router.replace("/auth/login"); return; }
    if (role && role !== "FARMER") {
      const homes: Record<string, string> = {
        CUSTOMER: "/shop",
        DRIVER:   "/deliveries",
        ADMIN:    "/admin/dashboard",
      };
      router.replace(homes[role] ?? "/");
    }
  }, [isHydrated, isAuthenticated, role, router]);

  async function handleLogout() {
    await logout();
    router.replace("/auth/login");
  }

  if (!isHydrated || !isAuthenticated || role !== "FARMER") return null;

  return (
    <div className="min-h-screen bg-neutral-50 flex">
      {/* Sidebar */}
      <aside className="hidden lg:flex flex-col w-60 shrink-0 bg-white border-r border-neutral-100 px-4 py-6">
        {/* Brand */}
        <Link href="/dashboard" className="flex items-center gap-2.5 px-4 mb-8">
          <div className="h-8 w-8 rounded-lg bg-brand-600 flex items-center justify-center">
            <Leaf className="h-4 w-4 text-white" />
          </div>
          <span className="font-display font-bold text-neutral-900 text-lg">Proagromark</span>
        </Link>

        {/* Nav */}
        <nav className="flex-1 space-y-1">
          {NAV_ITEMS.map((item) => (
            <NavItem key={item.href} {...item} />
          ))}
        </nav>

        {/* User footer */}
        <div className="mt-6 pt-6 border-t border-neutral-100">
          <div className="flex items-center gap-3 px-4 py-2 mb-2">
            <div className="h-8 w-8 rounded-full bg-brand-100 flex items-center justify-center shrink-0">
              <span className="text-brand-700 text-sm font-bold">
                {user?.first_name?.[0] ?? "F"}
              </span>
            </div>
            <div className="min-w-0">
              <p className="text-sm font-medium text-neutral-900 truncate">{user?.full_name}</p>
              <p className="text-xs text-neutral-400 truncate">{user?.email}</p>
            </div>
          </div>
          <button
            onClick={handleLogout}
            className="w-full flex items-center gap-3 px-4 py-2.5 rounded-xl text-sm text-neutral-600
                       hover:bg-neutral-100 hover:text-neutral-900 transition-colors"
          >
            <LogOut className="h-4 w-4 text-neutral-400" />
            Sign out
          </button>
        </div>
      </aside>

      {/* Main */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top bar */}
        <header className="h-14 bg-white border-b border-neutral-100 flex items-center justify-between px-6 shrink-0">
          <div />
          <div className="flex items-center gap-3">
            <NotificationBell />
            <Link href="/dashboard/profile"
              className="h-8 w-8 rounded-full bg-neutral-100 flex items-center justify-center hover:bg-neutral-200 transition-colors">
              <User className="h-4 w-4 text-neutral-600" />
            </Link>
          </div>
        </header>

        {/* Page content */}
        <main className="flex-1 overflow-auto">
          {children}
        </main>
      </div>
    </div>
  );
}
