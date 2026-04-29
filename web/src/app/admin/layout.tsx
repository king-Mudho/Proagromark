"use client";

/**
 * app/admin/layout.tsx
 * Admin panel shell — enforces ADMIN role, provides sidebar nav.
 */

import { useEffect } from "react";
import { useRouter, usePathname } from "next/navigation";
import Link from "next/link";
import {
  LayoutDashboard, Users, Tractor, ShoppingCart,
  Truck, BarChart2, Settings, FileText, Leaf, LogOut, ChevronRight,
} from "lucide-react";
import { useAuthStore, selectUserRole, selectIsAuthenticated } from "@/store/auth.store";
import { NotificationBell } from "@/components/notifications/NotificationBell";

const NAV = [
  { href: "/admin/dashboard",  icon: LayoutDashboard, label: "Dashboard"  },
  { href: "/admin/users",      icon: Users,            label: "Users"      },
  { href: "/admin/farmers",    icon: Tractor,          label: "Farmers / KYC" },
  { href: "/admin/orders",     icon: ShoppingCart,     label: "Orders"     },
  { href: "/admin/logistics",  icon: Truck,            label: "Logistics"  },
  { href: "/admin/analytics",  icon: BarChart2,        label: "Analytics"  },
  { href: "/admin/config",     icon: Settings,         label: "Config"     },
  { href: "/admin/audit",      icon: FileText,         label: "Audit Log"  },
];

function NavItem({ href, icon: Icon, label }: { href: string; icon: React.ElementType; label: string }) {
  const pathname = usePathname();
  const active = pathname === href || pathname.startsWith(href + "/");
  return (
    <Link href={href}
      className={`flex items-center gap-3 px-4 py-2.5 rounded-xl text-sm font-medium transition-all group
        ${active ? "bg-neutral-900 text-white" : "text-neutral-400 hover:bg-neutral-800 hover:text-white"}`}>
      <Icon className="h-4 w-4 shrink-0" />
      {label}
      {active && <ChevronRight className="h-3.5 w-3.5 ml-auto opacity-50" />}
    </Link>
  );
}

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  const router        = useRouter();
  const role          = useAuthStore(selectUserRole);
  const isAuth        = useAuthStore(selectIsAuthenticated);
  const isHydrated    = useAuthStore((s) => s.isHydrated);
  const user          = useAuthStore((s) => s.user);
  const { logout }    = useAuthStore();

  useEffect(() => {
    if (!isHydrated) return;
    if (!isAuth)        { router.replace("/auth/login"); return; }
    if (role !== "ADMIN") { router.replace("/"); }
  }, [isHydrated, isAuth, role, router]);

  async function handleLogout() {
    await logout();
    router.replace("/auth/login");
  }

  if (!isHydrated || !isAuth || role !== "ADMIN") return null;

  return (
    <div className="min-h-screen flex bg-neutral-950">
      {/* Dark sidebar */}
      <aside className="hidden lg:flex flex-col w-60 shrink-0 bg-neutral-900 px-4 py-6">
        <div className="flex items-center gap-2.5 px-4 mb-8">
          <div className="h-8 w-8 rounded-lg bg-brand-600 flex items-center justify-center">
            <Leaf className="h-4 w-4 text-white" />
          </div>
          <div>
            <span className="font-display font-bold text-white text-sm">Proagromark</span>
            <p className="text-2xs text-neutral-500 font-medium">Admin Panel</p>
          </div>
        </div>

        <nav className="flex-1 space-y-1">
          {NAV.map((item) => <NavItem key={item.href} {...item} />)}
        </nav>

        <div className="pt-6 border-t border-neutral-800">
          <div className="flex items-center gap-3 px-4 py-2 mb-2">
            <div className="h-8 w-8 rounded-full bg-neutral-700 flex items-center justify-center shrink-0">
              <span className="text-white text-xs font-bold">{user?.first_name?.[0]}</span>
            </div>
            <div className="min-w-0">
              <p className="text-sm font-medium text-white truncate">{user?.full_name}</p>
              <p className="text-2xs text-neutral-500 truncate">{user?.email}</p>
            </div>
          </div>
          <button onClick={handleLogout}
            className="w-full flex items-center gap-3 px-4 py-2.5 rounded-xl text-sm text-neutral-400
                       hover:bg-neutral-800 hover:text-white transition-colors">
            <LogOut className="h-4 w-4" /> Sign out
          </button>
        </div>
      </aside>

      {/* Content */}
      <div className="flex-1 flex flex-col min-w-0 bg-neutral-50">
        <header className="h-14 bg-white border-b border-neutral-100 flex items-center justify-end px-6 shrink-0 gap-3">
          <NotificationBell />
          <span className="badge bg-red-100 text-red-700 text-2xs font-bold">ADMIN</span>
        </header>
        <main className="flex-1 overflow-auto">{children}</main>
      </div>
    </div>
  );
}
