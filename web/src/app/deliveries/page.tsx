"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { motion } from "framer-motion";
import {
  CheckCircle2, Clock, DollarSign, Loader2, MapPin,
  Navigation, PackageCheck, Power, Truck,
} from "lucide-react";
import toast from "react-hot-toast";
import { logisticsApi } from "@/lib/api/logistics.api";
import type { Delivery } from "@/types";

const ACTIVE_STATUSES = ["ASSIGNED", "ACCEPTED", "PICKED_UP", "IN_TRANSIT"];

function StatTile({
  label,
  value,
  icon,
}: {
  label: string;
  value: string | number;
  icon: React.ReactNode;
}) {
  return (
    <div className="rounded-xl border border-neutral-100 bg-white p-4 shadow-card">
      <div className="mb-3 flex h-10 w-10 items-center justify-center rounded-xl bg-brand-50 text-brand-700">
        {icon}
      </div>
      <p className="text-2xl font-bold text-neutral-900">{value}</p>
      <p className="mt-1 text-sm text-neutral-500">{label}</p>
    </div>
  );
}

function DeliveryCard({ delivery }: { delivery: Delivery }) {
  const queryClient = useQueryClient();
  const nextStatus: Record<string, string> = {
    ASSIGNED: "ACCEPTED",
    ACCEPTED: "PICKED_UP",
    PICKED_UP: "IN_TRANSIT",
    IN_TRANSIT: "DELIVERED",
  };

  const mutation = useMutation({
    mutationFn: (status: string) =>
      logisticsApi.updateStatus(delivery.id, {
        status,
        note: `Driver marked delivery as ${status.toLowerCase().replace("_", " ")}.`,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["driver", "deliveries"] });
      toast.success("Delivery updated.");
    },
    onError: (err: any) => toast.error(err.message || "Could not update delivery."),
  });

  const action = nextStatus[delivery.status];

  return (
    <div className="rounded-xl border border-neutral-100 bg-white p-5 shadow-card">
      <div className="flex flex-col gap-4 md:flex-row md:items-start md:justify-between">
        <div>
          <div className="mb-2 flex flex-wrap items-center gap-2">
            <span className="badge-neutral">{delivery.status.replace("_", " ")}</span>
            <span className="text-xs font-medium text-neutral-400">Order {delivery.order_reference}</span>
          </div>
          <h3 className="font-semibold text-neutral-900">{delivery.customer_name || "Customer delivery"}</h3>
          <p className="mt-1 text-sm text-neutral-500">{delivery.farmer_name}</p>
        </div>

        {action && (
          <button
            onClick={() => mutation.mutate(action)}
            disabled={mutation.isPending}
            className="btn-md btn-primary shrink-0"
          >
            {mutation.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <PackageCheck className="h-4 w-4" />}
            Mark {action.replace("_", " ").toLowerCase()}
          </button>
        )}
      </div>

      <div className="mt-5 grid gap-3 md:grid-cols-2">
        <div className="rounded-xl bg-neutral-50 p-3">
          <p className="mb-1 flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-neutral-400">
            <MapPin className="h-3.5 w-3.5" />
            Pickup
          </p>
          <p className="text-sm text-neutral-700">{delivery.pickup_address}</p>
        </div>
        <div className="rounded-xl bg-neutral-50 p-3">
          <p className="mb-1 flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-neutral-400">
            <Navigation className="h-3.5 w-3.5" />
            Dropoff
          </p>
          <p className="text-sm text-neutral-700">{delivery.dropoff_address}</p>
        </div>
      </div>
    </div>
  );
}

export default function DriverDeliveriesPage() {
  const queryClient = useQueryClient();

  const deliveriesQuery = useQuery({
    queryKey: ["driver", "deliveries"],
    queryFn: () => logisticsApi.listDriverDeliveries(),
  });

  const earningsQuery = useQuery({
    queryKey: ["driver", "earnings-summary"],
    queryFn: () => logisticsApi.getEarningsSummary(),
  });

  const availabilityMutation = useMutation({
    mutationFn: (online: boolean) => logisticsApi.setAvailability(online, online),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["driver", "profile"] });
      toast.success("Availability updated.");
    },
    onError: (err: any) => toast.error(err.message || "Could not update availability."),
  });

  const deliveries: Delivery[] = deliveriesQuery.data?.results ?? [];
  const activeDeliveries = deliveries.filter((item) => ACTIVE_STATUSES.includes(item.status));
  const earnings = earningsQuery.data?.data ?? {};

  return (
    <div className="min-h-screen bg-neutral-50">
      <header className="border-b border-neutral-100 bg-white">
        <div className="container-app flex flex-col gap-4 py-5 md:flex-row md:items-center md:justify-between">
          <div className="flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-neutral-900 text-white">
              <Truck className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-display-sm text-neutral-900">Driver Workspace</h1>
              <p className="text-sm text-neutral-500">Manage assigned deliveries and earnings.</p>
            </div>
          </div>
          <button
            onClick={() => availabilityMutation.mutate(true)}
            disabled={availabilityMutation.isPending}
            className="btn-md btn-primary"
          >
            {availabilityMutation.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Power className="h-4 w-4" />}
            Go online
          </button>
        </div>
      </header>

      <main className="container-app py-8">
        <div className="mb-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <StatTile label="Active Deliveries" value={activeDeliveries.length} icon={<Truck className="h-5 w-5" />} />
          <StatTile label="Completed" value={earnings.total_deliveries as number ?? 0} icon={<CheckCircle2 className="h-5 w-5" />} />
          <StatTile label="This Month" value={`$${Number(earnings.this_month_earnings ?? 0).toLocaleString()}`} icon={<DollarSign className="h-5 w-5" />} />
          <StatTile label="Pending Payout" value={`$${Number(earnings.pending_payout ?? 0).toLocaleString()}`} icon={<Clock className="h-5 w-5" />} />
        </div>

        <div className="mb-4 flex items-end justify-between gap-4">
          <div>
            <h2 className="text-display-sm text-neutral-900">Assigned Deliveries</h2>
            <p className="text-sm text-neutral-500">Update each delivery as it moves through the route.</p>
          </div>
        </div>

        {deliveriesQuery.isLoading ? (
          <div className="space-y-4">
            {Array.from({ length: 3 }).map((_, index) => (
              <div key={index} className="skeleton h-36 rounded-xl" />
            ))}
          </div>
        ) : deliveriesQuery.isError ? (
          <div className="rounded-xl border border-red-100 bg-red-50 p-6 text-sm text-red-700">
            Could not load your deliveries. Please refresh the page.
          </div>
        ) : deliveries.length === 0 ? (
          <div className="rounded-xl border border-neutral-100 bg-white p-10 text-center shadow-card">
            <Truck className="mx-auto mb-4 h-10 w-10 text-neutral-300" />
            <h3 className="font-semibold text-neutral-900">No deliveries assigned</h3>
            <p className="mt-1 text-sm text-neutral-500">New delivery jobs will appear here when dispatch assigns them.</p>
          </div>
        ) : (
          <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="space-y-4">
            {deliveries.map((delivery) => (
              <DeliveryCard key={delivery.id} delivery={delivery} />
            ))}
          </motion.div>
        )}
      </main>
    </div>
  );
}
