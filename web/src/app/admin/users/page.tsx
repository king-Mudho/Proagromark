"use client";

import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { motion } from "framer-motion";
import {
  Search, UserCheck, UserX, Filter, Shield,
  Tractor, ShoppingBag, Truck, MoreVertical,
} from "lucide-react";
import toast from "react-hot-toast";
import { adminApi } from "@/lib/api/admin.api";
import type { User } from "@/types";

const ROLE_CONFIG: Record<string, { icon: React.ReactNode; color: string }> = {
  FARMER:   { icon: <Tractor className="h-3.5 w-3.5"   />, color: "badge bg-brand-100 text-brand-700"   },
  CUSTOMER: { icon: <ShoppingBag className="h-3.5 w-3.5" />, color: "badge bg-blue-100 text-blue-700"  },
  DRIVER:   { icon: <Truck className="h-3.5 w-3.5"     />, color: "badge bg-amber-100 text-amber-700"  },
  ADMIN:    { icon: <Shield className="h-3.5 w-3.5"    />, color: "badge bg-purple-100 text-purple-700" },
};

function UserRow({ user, onToggle }: { user: User; onToggle: (u: User) => void }) {
  const roleCfg = ROLE_CONFIG[user.role] ?? ROLE_CONFIG.CUSTOMER;

  return (
    <tr className="border-b border-neutral-100 hover:bg-neutral-50/50 transition-colors">
      <td className="px-4 py-3">
        <div className="flex items-center gap-3">
          <div className="h-9 w-9 rounded-full bg-brand-100 flex items-center justify-center text-brand-700 font-semibold text-sm shrink-0">
            {user.first_name?.[0] ?? user.email[0].toUpperCase()}
          </div>
          <div>
            <p className="text-sm font-medium text-neutral-900">{user.first_name} {user.last_name}</p>
            <p className="text-xs text-neutral-500">{user.email}</p>
          </div>
        </div>
      </td>
      <td className="px-4 py-3">
        <span className={`${roleCfg.color} flex items-center gap-1 w-fit`}>
          {roleCfg.icon} {user.role}
        </span>
      </td>
      <td className="px-4 py-3 text-xs text-neutral-500">
        {(user as any).phone || "—"}
      </td>
      <td className="px-4 py-3">
        <div className="flex items-center gap-2">
          <span className={`badge text-2xs ${user.is_active ? "badge-success" : "badge-error"}`}>
            {user.is_active ? "Active" : "Inactive"}
          </span>
          {user.is_verified && (
            <span className="badge text-2xs badge-info">Verified</span>
          )}
        </div>
      </td>
      <td className="px-4 py-3 text-xs text-neutral-500">
        {new Date((user as any).created_at).toLocaleDateString("en-ZW", {
          day: "numeric", month: "short", year: "numeric"
        })}
      </td>
      <td className="px-4 py-3">
        <button
          onClick={() => onToggle(user)}
          className={`btn-sm ${user.is_active ? "btn-danger" : "btn-primary"} gap-1`}
        >
          {user.is_active
            ? <><UserX className="h-3.5 w-3.5" /> Deactivate</>
            : <><UserCheck className="h-3.5 w-3.5" /> Activate</>}
        </button>
      </td>
    </tr>
  );
}

const ROLE_TABS = [
  { label: "All",      value: "" },
  { label: "Farmers",  value: "FARMER"   },
  { label: "Customers",value: "CUSTOMER" },
  { label: "Drivers",  value: "DRIVER"   },
  { label: "Admins",   value: "ADMIN"    },
];

export default function AdminUsersPage() {
  const queryClient = useQueryClient();
  const [roleFilter, setRoleFilter] = useState("");
  const [search,     setSearch]     = useState("");
  const [page,       setPage]       = useState(1);

  const { data, isLoading } = useQuery({
    queryKey: ["admin", "users", roleFilter, search, page],
    queryFn:  () => adminApi.listUsers({ role: roleFilter || undefined, search: search || undefined, page }),
  });

  const users: User[]   = (data as any)?.results ?? [];
  const totalCount      = (data as any)?.count ?? 0;
  const totalPages      = (data as any)?.total_pages ?? 1;

  const toggleMutation = useMutation({
    mutationFn: (user: User) => adminApi.updateUser(user.id, { is_active: !user.is_active }),
    onSuccess: (_, user) => {
      toast.success(`User ${user.is_active ? "deactivated" : "activated"}.`);
      queryClient.invalidateQueries({ queryKey: ["admin", "users"] });
    },
    onError: (err: any) => toast.error(err.message || "Failed to update user."),
  });

  return (
    <div className="container-app py-8">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-display-md text-neutral-900">User Management</h1>
          <p className="text-sm text-neutral-500 mt-1">{totalCount.toLocaleString()} total users</p>
        </div>
      </div>

      {/* Filters */}
      <div className="flex flex-col sm:flex-row gap-4 mb-6">
        <div className="flex gap-1 bg-neutral-100 rounded-xl p-1 overflow-x-auto">
          {ROLE_TABS.map((tab) => (
            <button
              key={tab.value}
              onClick={() => { setRoleFilter(tab.value); setPage(1); }}
              className={`px-3 py-1.5 rounded-lg text-sm font-medium whitespace-nowrap transition-all
                ${roleFilter === tab.value ? "bg-white text-neutral-900 shadow-card" : "text-neutral-500 hover:text-neutral-700"}`}
            >
              {tab.label}
            </button>
          ))}
        </div>
        <div className="relative max-w-xs">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-neutral-400" />
          <input
            value={search}
            onChange={(e) => { setSearch(e.target.value); setPage(1); }}
            placeholder="Search by name or email…"
            className="input pl-9"
          />
        </div>
      </div>

      {/* Table */}
      <div className="card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead className="border-b border-neutral-100 bg-neutral-50">
              <tr>
                {["User", "Role", "Phone", "Status", "Joined", "Action"].map((h) => (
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
                      {Array.from({ length: 6 }).map((_, j) => (
                        <td key={j} className="px-4 py-3"><div className="skeleton h-4 rounded" /></td>
                      ))}
                    </tr>
                  ))
                : users.length === 0
                ? <tr>
                    <td colSpan={6} className="px-4 py-16 text-center text-neutral-400 text-sm">
                      No users found
                    </td>
                  </tr>
                : users.map((user) => (
                    <UserRow
                      key={user.id}
                      user={user}
                      onToggle={(u) => toggleMutation.mutate(u)}
                    />
                  ))}
            </tbody>
          </table>
        </div>

        {/* Pagination */}
        {totalPages > 1 && (
          <div className="flex items-center justify-between px-4 py-3 border-t border-neutral-100">
            <p className="text-xs text-neutral-500">
              Page {page} of {totalPages} · {totalCount} users
            </p>
            <div className="flex gap-2">
              <button
                disabled={page === 1}
                onClick={() => setPage((p) => p - 1)}
                className="btn-sm btn-secondary disabled:opacity-40"
              >
                ← Prev
              </button>
              <button
                disabled={page >= totalPages}
                onClick={() => setPage((p) => p + 1)}
                className="btn-sm btn-secondary disabled:opacity-40"
              >
                Next →
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
