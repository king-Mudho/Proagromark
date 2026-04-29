"use client";

import { useState, useRef } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { motion, AnimatePresence } from "framer-motion";
import { Upload, FileText, CheckCircle2, Clock, XCircle, Loader2, X } from "lucide-react";
import toast from "react-hot-toast";
import { farmerApi } from "@/lib/api/farmer.api";

type KYCStatus = "PENDING" | "APPROVED" | "REJECTED" | "NOT_SUBMITTED";

// ─── Status display ───────────────────────────────────────────────────────────

function KYCStatusCard({ status, reason }: { status: KYCStatus; reason?: string }) {
  const config = {
    APPROVED: {
      icon: <CheckCircle2 className="h-8 w-8 text-success" />,
      title: "KYC Approved",
      body: "Your identity has been verified. You can now list products and accept orders.",
      bg: "bg-success-light border-emerald-200",
    },
    PENDING: {
      icon: <Clock className="h-8 w-8 text-warning" />,
      title: "Under Review",
      body: "Your documents are being reviewed by our team. This usually takes 1–2 business days.",
      bg: "bg-warning-light border-amber-200",
    },
    REJECTED: {
      icon: <XCircle className="h-8 w-8 text-error" />,
      title: "Submission Rejected",
      body: reason || "Your documents were not accepted. Please resubmit with clear, valid documents.",
      bg: "bg-error-light border-red-200",
    },
    NOT_SUBMITTED: {
      icon: <FileText className="h-8 w-8 text-neutral-400" />,
      title: "KYC Required",
      body: "Upload your identity documents to start selling. Approval typically takes 1–2 business days.",
      bg: "bg-neutral-50 border-neutral-200",
    },
  }[status];

  return (
    <div className={`flex items-start gap-4 rounded-2xl border p-5 mb-8 ${config.bg}`}>
      {config.icon}
      <div>
        <p className="font-semibold text-neutral-900">{config.title}</p>
        <p className="text-sm text-neutral-600 mt-1">{config.body}</p>
      </div>
    </div>
  );
}

// ─── File Drop Zone ───────────────────────────────────────────────────────────

function FileDropZone({
  label, accept, file, onSelect, onRemove,
}: {
  label: string;
  accept: string;
  file: File | null;
  onSelect: (f: File) => void;
  onRemove: () => void;
}) {
  const inputRef  = useRef<HTMLInputElement>(null);
  const [drag, setDrag] = useState(false);

  function handleDrop(e: React.DragEvent) {
    e.preventDefault();
    setDrag(false);
    const f = e.dataTransfer.files[0];
    if (f) onSelect(f);
  }

  return (
    <div>
      <p className="text-sm font-medium text-neutral-700 mb-2">{label}</p>
      {file ? (
        <div className="flex items-center gap-3 rounded-xl border border-brand-200 bg-brand-50 px-4 py-3">
          <FileText className="h-5 w-5 text-brand-600 shrink-0" />
          <span className="text-sm text-neutral-800 flex-1 truncate">{file.name}</span>
          <span className="text-xs text-neutral-400">{(file.size / 1024).toFixed(0)} KB</span>
          <button onClick={onRemove} className="text-neutral-400 hover:text-error transition-colors">
            <X className="h-4 w-4" />
          </button>
        </div>
      ) : (
        <div
          onDragOver={(e) => { e.preventDefault(); setDrag(true); }}
          onDragLeave={() => setDrag(false)}
          onDrop={handleDrop}
          onClick={() => inputRef.current?.click()}
          className={`cursor-pointer rounded-xl border-2 border-dashed transition-colors p-8 text-center
            ${drag ? "border-brand-400 bg-brand-50" : "border-neutral-200 hover:border-brand-300 hover:bg-neutral-50"}`}
        >
          <Upload className="h-6 w-6 text-neutral-400 mx-auto mb-2" />
          <p className="text-sm text-neutral-600">
            <span className="font-medium text-brand-600">Click to upload</span> or drag and drop
          </p>
          <p className="text-xs text-neutral-400 mt-1">PDF, JPEG or PNG • Max 10MB</p>
          <input
            ref={inputRef}
            type="file"
            accept={accept}
            className="hidden"
            onChange={(e) => { const f = e.target.files?.[0]; if (f) onSelect(f); }}
          />
        </div>
      )}
    </div>
  );
}

// ─── Main KYC Page ────────────────────────────────────────────────────────────

const ID_TYPES = [
  { value: "NATIONAL_ID",      label: "National ID" },
  { value: "PASSPORT",         label: "Passport" },
  { value: "DRIVERS_LICENSE",  label: "Driver's License" },
] as const;

export default function KYCPage() {
  const queryClient = useQueryClient();
  const [idType,    setIdType]    = useState<string>("NATIONAL_ID");
  const [idFile,    setIdFile]    = useState<File | null>(null);
  const [bizFile,   setBizFile]   = useState<File | null>(null);

  const { data: kycData, isLoading } = useQuery({
    queryKey: ["farmer", "kyc-status"],
    queryFn:  () => farmerApi.getKYCStatus(),
  });

  const kycStatus: KYCStatus = (kycData as any)?.data?.kyc_status ?? "NOT_SUBMITTED";
  const rejectionReason      = (kycData as any)?.data?.kyc_rejection_reason;

  const submitMutation = useMutation({
    mutationFn: (form: FormData) => farmerApi.submitKYC(form),
    onSuccess: () => {
      toast.success("KYC documents submitted successfully.");
      queryClient.invalidateQueries({ queryKey: ["farmer"] });
      setIdFile(null);
      setBizFile(null);
    },
    onError: (err: any) => {
      toast.error(err.message || "Submission failed. Please try again.");
    },
  });

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!idFile) { toast.error("Please upload your ID document."); return; }
    const form = new FormData();
    form.append("id_document_type", idType);
    form.append("id_document", idFile);
    if (bizFile) form.append("business_registration", bizFile);
    submitMutation.mutate(form);
  }

  const canResubmit = kycStatus === "REJECTED" || kycStatus === "NOT_SUBMITTED";

  if (isLoading) {
    return (
      <div className="container-app py-8">
        <div className="skeleton h-8 w-48 rounded mb-4" />
        <div className="skeleton h-24 w-full rounded-2xl mb-6" />
        <div className="skeleton h-64 w-full rounded-2xl" />
      </div>
    );
  }

  return (
    <div className="container-app py-8 max-w-2xl">
      <h1 className="text-display-md text-neutral-900 mb-2">Identity Verification</h1>
      <p className="text-neutral-500 text-sm mb-8">
        We need to verify your identity before you can sell on Proagromark.
      </p>

      <KYCStatusCard status={kycStatus} reason={rejectionReason} />

      <AnimatePresence>
        {canResubmit && (
          <motion.form
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            onSubmit={handleSubmit}
            className="card p-6 space-y-6"
          >
            <div>
              <p className="text-sm font-medium text-neutral-700 mb-3">ID Document Type</p>
              <div className="grid grid-cols-3 gap-3">
                {ID_TYPES.map(({ value, label }) => (
                  <button
                    key={value}
                    type="button"
                    onClick={() => setIdType(value)}
                    className={`py-2.5 px-3 rounded-xl border-2 text-sm font-medium transition-all ${
                      idType === value
                        ? "border-brand-500 bg-brand-50 text-brand-700"
                        : "border-neutral-200 text-neutral-600 hover:border-neutral-300"
                    }`}
                  >
                    {label}
                  </button>
                ))}
              </div>
            </div>

            <FileDropZone
              label="ID Document *"
              accept=".pdf,.jpg,.jpeg,.png"
              file={idFile}
              onSelect={setIdFile}
              onRemove={() => setIdFile(null)}
            />

            <FileDropZone
              label="Business Registration (optional)"
              accept=".pdf,.jpg,.jpeg,.png"
              file={bizFile}
              onSelect={setBizFile}
              onRemove={() => setBizFile(null)}
            />

            <button
              type="submit"
              disabled={!idFile || submitMutation.isPending}
              className="btn-md btn-primary w-full"
            >
              {submitMutation.isPending
                ? <><Loader2 className="h-4 w-4 animate-spin" /> Submitting…</>
                : "Submit for Verification"}
            </button>
          </motion.form>
        )}
      </AnimatePresence>
    </div>
  );
}
