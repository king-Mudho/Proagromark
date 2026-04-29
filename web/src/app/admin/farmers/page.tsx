"use client";

/**
 * app/admin/farmers/page.tsx
 * Admin KYC pipeline — review, approve, reject farmer verification requests.
 */

import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { CheckCircle2, XCircle, Clock, ChevronDown, ChevronUp, Search } from "lucide-react";
import toast from "react-hot-toast";
import { adminApi } from "@/lib/api/admin.api";
import { QK } from "@/lib/query-keys";

const KYC_TABS = [
  { label: "Pending",  value: "PENDING",  color: "text-amber-600 bg-amber-50 border-amber-200"  },
  { label: "Approved", value: "APPROVED", color: "text-success bg-success-light border-success-light" },
  { label: "Rejected", value: "REJECTED", color: "text-error bg-error-light border-error-light"  },
];

function FarmerKYCRow({ farmer, onApprove, onReject }: {
  farmer: any;
  onApprove: (id: string) => void;
  onReject:  (id: string, reason: string) => void;
}) {
  const [expanded, setExpanded]     = useState(false);
  const [rejectReason, setReason]   = useState("");
  const [showReject, setShowReject] = useState(false);

  return (
    <div className="card overflow-hidden mb-3">
      <button
        className="w-full flex items-center justify-between px-5 py-4 hover:bg-neutral-50 transition-colors"
        onClick={() => setExpanded((v) => !v)}
      >
        <div className="flex items-center gap-4">
          <div className="h-10 w-10 rounded-xl bg-brand-100 flex items-center justify-center shrink-0">
            <span className="text-brand-700 font-bold text-sm">
              {farmer.user?.first_name?.[0] ?? "F"}
            </span>
          </div>
          <div className="text-left">
            <p className="font-medium text-neutral-900 text-sm">{farmer.farm_name || farmer.user?.full_name}</p>
            <p className="text-xs text-neutral-500">{farmer.user?.email} · {farmer.province}</p>
          </div>
        </div>
        <div className="flex items-center gap-3">
          <span className={`badge border text-xs ${
            KYC_TABS.find((t) => t.value === farmer.kyc_status)?.color ?? ""
          }`}>
            {farmer.kyc_status}
          </span>
          {expanded ? <ChevronUp className="h-4 w-4 text-neutral-400" /> : <ChevronDown className="h-4 w-4 text-neutral-400" />}
        </div>
      </button>

      {expanded && (
        <div className="border-t border-neutral-100 px-5 py-4 space-y-4">
          <div className="grid grid-cols-2 gap-4 text-sm">
            {[
              ["Farm Name",    farmer.farm_name || "—"],
              ["Province",     farmer.province  || "—"],
              ["Farm Size",    farmer.farm_size_hectares ? `${farmer.farm_size_hectares} ha` : "—"],
              ["Submitted",    farmer.kyc_submitted_at ? new Date(farmer.kyc_submitted_at).toLocaleDateString("en-ZW") : "—"],
              ["ID Doc Type",  farmer.id_document_type || "—"],
              ["Rating",       `${farmer.rating ?? 0} ★ (${farmer.rating_count ?? 0} reviews)`],
            ].map(([label, value]) => (
              <div key={label as string}>
                <p className="text-neutral-400 text-xs">{label as string}</p>
                <p className="text-neutral-800 font-medium mt-0.5">{value as string}</p>
              </div>
            ))}
          </div>

          {/* Document links */}
          {farmer.id_document && (
            <a href={farmer.id_document} target="_blank" rel="noopener noreferrer"
              className="text-brand-600 text-sm hover:underline flex items-center gap-1">
              View ID Document ↗
            </a>
          )}

          {/* Actions */}
          {farmer.kyc_status === "PENDING" && (
            <div className="flex items-start gap-3 pt-2">
              <button
                onClick={() => onApprove(farmer.id)}
                className="btn-md btn-primary gap-2"
              >
                <CheckCircle2 className="h-4 w-4" /> Approve
              </button>

              {showReject ? (
                <div className="flex-1 space-y-2">
                  <textarea
                    className="input min-h-[80px] resize-none text-sm"
                    placeholder="Reason for rejection (required)…"
                    value={rejectReason}
                    onChange={(e) => setReason(e.target.value)}
                  />
                  <div className="flex gap-2">
                    <button
                      onClick={() => { onReject(farmer.id, rejectReason); setShowReject(false); setReason(""); }}
                      disabled={!rejectReason.trim()}
                      className="btn-sm btn-danger disabled:opacity-40"
                    >
                      Confirm Rejection
                    </button>
                    <button onClick={() => setShowReject(false)} className="btn-sm btn-secondary">
                      Cancel
                    </button>
                  </div>
                </div>
              ) : (
                <button onClick={() => setShowReject(true)} className="btn-md btn-danger gap-2">
                  <XCircle className="h-4 w-4" /> Reject
                </button>
              )}
            </div>
          )}

          {farmer.kyc_status === "REJECTED" && farmer.kyc_rejection_reason && (
            <div className="p-3 bg-error-light rounded-xl text-sm">
              <p className="text-error font-medium mb-0.5">Rejection reason:</p>
              <p className="text-neutral-700">{farmer.kyc_rejection_reason}</p>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export default function AdminFarmersPage() {
  const queryClient = useQueryClient();
  const [tab, setTab]     = useState("PENDING");
  const [search, setSearch] = useState("");
  const [page, setPage]   = useState(1);

  const { data, isLoading } = useQuery({
    queryKey: QK.admin.users({ role: "FARMER", search: search || undefined, page }),
    queryFn:  () => adminApi.listUsers({ role: "FARMER", search: search || undefined, page }),
    staleTime: 15_000,
  });

  const farmers = ((data as any)?.results ?? []).filter((u: any) => {
    if (tab === "PENDING")  return u.farmer_profile?.kyc_status === "PENDING"  || !u.farmer_profile?.kyc_status;
    if (tab === "APPROVED") return u.farmer_profile?.kyc_status === "APPROVED";
    if (tab === "REJECTED") return u.farmer_profile?.kyc_status === "REJECTED";
    return true;
  });

  const approveMutation = useMutation({
    mutationFn: (farmerId: string) => adminApi.approveFarmerKYC(farmerId),
    onSuccess:  () => { toast.success("KYC approved."); queryClient.invalidateQueries({ queryKey: QK.admin.users() }); },
    onError:    (e: any) => toast.error(e.message || "Failed to approve."),
  });

  const rejectMutation = useMutation({
    mutationFn: ({ farmerId, reason }: { farmerId: string; reason: string }) =>
      adminApi.rejectFarmerKYC(farmerId, reason),
    onSuccess:  () => { toast.success("KYC rejected."); queryClient.invalidateQueries({ queryKey: QK.admin.users() }); },
    onError:    (e: any) => toast.error(e.message || "Failed to reject."),
  });

  return (
    <div className="container-app py-8">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-display-md text-neutral-900">Farmer KYC Pipeline</h1>
          <p className="text-sm text-neutral-500 mt-1">Review and verify farmer identity documents</p>
        </div>
      </div>

      {/* Tabs + Search */}
      <div className="flex flex-col sm:flex-row gap-4 mb-6">
        <div className="flex gap-1 bg-neutral-100 rounded-xl p-1">
          {KYC_TABS.map(({ label, value }) => (
            <button key={value} onClick={() => setTab(value)}
              className={`px-4 py-1.5 rounded-lg text-sm font-medium transition-all
                ${tab === value ? "bg-white text-neutral-900 shadow-card" : "text-neutral-500 hover:text-neutral-700"}`}>
              {label}
            </button>
          ))}
        </div>
        <div className="relative flex-1 max-w-sm">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-neutral-400" />
          <input value={search} onChange={(e) => { setSearch(e.target.value); setPage(1); }}
            placeholder="Search farmers…" className="input pl-9" />
        </div>
      </div>

      {/* List */}
      {isLoading ? (
        Array.from({ length: 4 }).map((_, i) => (
          <div key={i} className="card p-5 mb-3">
            <div className="flex items-center gap-4">
              <div className="skeleton h-10 w-10 rounded-xl" />
              <div className="space-y-2 flex-1">
                <div className="skeleton h-4 w-40 rounded" />
                <div className="skeleton h-3 w-56 rounded" />
              </div>
            </div>
          </div>
        ))
      ) : farmers.length === 0 ? (
        <div className="card p-12 text-center">
          <Clock className="h-10 w-10 text-neutral-200 mx-auto mb-3" />
          <p className="text-neutral-500 text-sm">No {tab.toLowerCase()} KYC applications.</p>
        </div>
      ) : farmers.map((user: any) => (
        <FarmerKYCRow
          key={user.id}
          farmer={{ ...user, ...(user.farmer_profile ?? {}) }}
          onApprove={(id) => approveMutation.mutate(id)}
          onReject={(id, reason) => rejectMutation.mutate({ farmerId: id, reason })}
        />
      ))}
    </div>
  );
}
