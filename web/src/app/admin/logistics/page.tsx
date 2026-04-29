"use client";

import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { motion } from "framer-motion";
import {
  Truck, UserCheck, MapPin, Clock, CheckCircle2,
  XCircle, AlertCircle, RefreshCw, Search, Filter,
} from "lucide-react";
import toast from "react-hot-toast";
import { logisticsApi } from "@/lib/api/logistics.api";
import type { Delivery, DriverProfile } from "@/types";

const STATUS_CONFIG: Record<string, { label: string; color: string; dot: string }> = {
  PENDING:    { label: "Pending",     color: "text-amber-600 bg-amber-50",   dot: "bg-amber-500"  },
  ASSIGNED:   { label: "Assigned",   color: "text-blue-600 bg-blue-50",     dot: "bg-blue-500"   },
  ACCEPTED:   { label: "Accepted",   color: "text-purple-600 bg-purple-50", dot: "bg-purple-500" },
  PICKED_UP:  { label: "Picked Up",  color: "text-orange-600 bg-orange-50", dot: "bg-orange-500" },
  IN_TRANSIT: { label: "In Transit", color: "text-brand-600 bg-brand-50",   dot: "bg-brand-500"  },
  DELIVERED:  { label: "Delivered",  color: "text-success bg-success-light", dot: "bg-success"   },
  FAILED:     { label: "Failed",     color: "text-error bg-error-light",    dot: "bg-error"      },
  REASSIGNED: { label: "Reassigned", color: "text-neutral-600 bg-neutral-100", dot: "bg-neutral-400" },
};

// ─── Assign Driver Modal ───────────────────────────────────────────────────────

function AssignDriverModal({
  delivery, onClose,
}: { delivery: Delivery; onClose: () => void }) {
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");
  const [selected, setSelected] = useState<string>("");

  const { data: driversData, isLoading } = useQuery({
    queryKey: ["logistics", "available-drivers"],
    queryFn:  () => logisticsApi.getAvailableDrivers(),
  });

  const drivers: DriverProfile[] = (driversData as any)?.data ?? [];
  const filtered = drivers.filter((d) =>
    d.name?.toLowerCase().includes(search.toLowerCase()) ||
    d.vehicle_registration?.toLowerCase().includes(search.toLowerCase())
  );

  const assignMutation = useMutation({
    mutationFn: () => logisticsApi.assignDriver(delivery.id, { driver_id: selected }),
    onSuccess: () => {
      toast.success("Driver assigned.");
      queryClient.invalidateQueries({ queryKey: ["logistics"] });
      onClose();
    },
    onError: (err: any) => toast.error(err.message || "Assignment failed."),
  });

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div className="absolute inset-0 bg-black/30 backdrop-blur-sm" onClick={onClose} />
      <motion.div
        initial={{ opacity: 0, scale: 0.95 }}
        animate={{ opacity: 1, scale: 1 }}
        className="relative card p-6 w-full max-w-md shadow-modal"
      >
        <h3 className="font-display font-semibold text-neutral-900 mb-1">Assign Driver</h3>
        <p className="text-sm text-neutral-500 mb-4">Order: {delivery.order_reference}</p>

        <div className="relative mb-4">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-neutral-400" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search drivers…"
            className="input pl-9"
          />
        </div>

        {isLoading ? (
          <div className="text-center py-8 text-neutral-400">Loading drivers…</div>
        ) : filtered.length === 0 ? (
          <div className="text-center py-8">
            <Truck className="h-8 w-8 text-neutral-200 mx-auto mb-2" />
            <p className="text-sm text-neutral-500">No available drivers</p>
          </div>
        ) : (
          <div className="space-y-2 max-h-64 overflow-y-auto scrollbar-thin mb-4">
            {filtered.map((driver: any) => (
              <button
                key={driver.id}
                onClick={() => setSelected(driver.id)}
                className={`w-full flex items-center gap-3 p-3 rounded-xl border-2 text-left transition-all
                  ${selected === driver.id
                    ? "border-brand-500 bg-brand-50"
                    : "border-neutral-100 hover:border-neutral-200"}`}
              >
                <div className="h-9 w-9 rounded-full bg-brand-100 flex items-center justify-center text-brand-700 font-semibold text-sm shrink-0">
                  {driver.name?.[0] ?? "D"}
                </div>
                <div className="flex-1 min-w-0">
                  <p className="font-medium text-sm text-neutral-900">{driver.name}</p>
                  <p className="text-xs text-neutral-500">
                    {driver.vehicle_type} • {driver.vehicle_registration} • ⭐ {Number(driver.rating).toFixed(1)}
                  </p>
                </div>
                <div className="h-2 w-2 rounded-full bg-success shrink-0" title="Online" />
              </button>
            ))}
          </div>
        )}

        <div className="flex gap-3">
          <button onClick={onClose} className="btn-md btn-secondary flex-1">Cancel</button>
          <button
            onClick={() => assignMutation.mutate()}
            disabled={!selected || assignMutation.isPending}
            className="btn-md btn-primary flex-1"
          >
            {assignMutation.isPending ? "Assigning…" : "Assign Driver"}
          </button>
        </div>
      </motion.div>
    </div>
  );
}

// ─── Delivery Row ─────────────────────────────────────────────────────────────

function DeliveryRow({
  delivery, onAssign,
}: { delivery: Delivery; onAssign: (d: Delivery) => void }) {
  const cfg = STATUS_CONFIG[delivery.status] ?? STATUS_CONFIG.PENDING;

  return (
    <tr className="border-b border-neutral-100 hover:bg-neutral-50/50 transition-colors">
      <td className="px-4 py-3">
        <p className="text-sm font-semibold text-neutral-900">{delivery.order_reference}</p>
        <p className="text-xs text-neutral-500 mt-0.5">{delivery.farmer_name}</p>
      </td>
      <td className="px-4 py-3">
        <p className="text-sm text-neutral-700">{delivery.customer_name}</p>
        <p className="text-xs text-neutral-400 flex items-center gap-1 mt-0.5">
          <MapPin className="h-3 w-3" />
          {(delivery as any).dropoff_address || "—"}
        </p>
      </td>
      <td className="px-4 py-3">
        {delivery.driver ? (
          <div>
            <p className="text-sm font-medium text-neutral-900">{delivery.driver.name}</p>
            <p className="text-xs text-neutral-500">{delivery.driver.vehicle_registration}</p>
          </div>
        ) : (
          <span className="text-xs text-neutral-400 italic">Unassigned</span>
        )}
      </td>
      <td className="px-4 py-3">
        <span className={`badge text-xs ${cfg.color}`}>
          <span className={`h-1.5 w-1.5 rounded-full ${cfg.dot}`} />
          {cfg.label}
        </span>
      </td>
      <td className="px-4 py-3 text-sm text-neutral-700">
        ${Number((delivery as any).delivery_fee ?? 0).toFixed(2)}
      </td>
      <td className="px-4 py-3">
        {["PENDING", "ASSIGNED", "ACCEPTED"].includes(delivery.status) && (
          <button
            onClick={() => onAssign(delivery)}
            className="btn-sm btn-outline gap-1"
          >
            <UserCheck className="h-3 w-3" />
            {delivery.status === "PENDING" ? "Assign" : "Reassign"}
          </button>
        )}
      </td>
    </tr>
  );
}

// ─── Main Dispatch Page ───────────────────────────────────────────────────────

const STATUS_TABS = [
  { label: "All",        value: "" },
  { label: "Unassigned", value: "_unassigned" },
  { label: "Active",     value: "IN_TRANSIT" },
  { label: "Delivered",  value: "DELIVERED" },
  { label: "Failed",     value: "FAILED" },
];

export default function LogisticsDispatchPage() {
  const [tab, setTab]         = useState("");
  const [assigning, setAssigning] = useState<Delivery | null>(null);

  const { data, isLoading, refetch, isRefetching } = useQuery({
    queryKey: ["logistics", "deliveries", tab],
    queryFn:  () => logisticsApi.listDeliveries({
      status:      tab && tab !== "_unassigned" ? tab : undefined,
      unassigned:  tab === "_unassigned" ? true : undefined,
    }),
    refetchInterval: 30_000,
  });

  const deliveries: Delivery[] = (data as any)?.results ?? [];
  const totalCount = (data as any)?.count ?? 0;

  return (
    <div className="container-app py-8">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-display-md text-neutral-900">Delivery Dispatch</h1>
          <p className="text-sm text-neutral-500 mt-1">{totalCount} total deliveries</p>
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
        {STATUS_TABS.map((t) => (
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

      {/* Table */}
      <div className="card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead className="border-b border-neutral-100 bg-neutral-50">
              <tr>
                {["Order", "Customer / Address", "Driver", "Status", "Fee", "Action"].map((h) => (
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
                : deliveries.length === 0
                ? <tr>
                    <td colSpan={6} className="px-4 py-16 text-center">
                      <Truck className="h-10 w-10 text-neutral-200 mx-auto mb-3" />
                      <p className="text-neutral-400 text-sm">No deliveries found</p>
                    </td>
                  </tr>
                : deliveries.map((d) => (
                    <DeliveryRow
                      key={d.id}
                      delivery={d}
                      onAssign={setAssigning}
                    />
                  ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Assign modal */}
      {assigning && (
        <AssignDriverModal
          delivery={assigning}
          onClose={() => setAssigning(null)}
        />
      )}
    </div>
  );
}
