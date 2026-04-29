"use client";

import { useState, useEffect, useRef } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { useQuery, useMutation } from "@tanstack/react-query";
import { motion, AnimatePresence } from "framer-motion";
import {
  CreditCard, Smartphone, Banknote, Loader2,
  CheckCircle2, XCircle, RefreshCw, ArrowLeft, Shield,
} from "lucide-react";
import toast from "react-hot-toast";
import { paymentApi, type PaymentMethod } from "@/lib/api/payment.api";
import { orderApi } from "@/lib/api/order.api";

// ─── Method config ────────────────────────────────────────────────────────────

const METHODS = [
  {
    id:          "PAYNOW" as PaymentMethod,
    label:       "Card / Bank Transfer",
    description: "Pay securely via Paynow — Visa, Mastercard, ZimSwitch",
    icon:        <CreditCard className="h-6 w-6" />,
    color:       "text-blue-600 bg-blue-50",
    requiresMobile: false,
  },
  {
    id:          "ECOCASH" as PaymentMethod,
    label:       "EcoCash",
    description: "Pay via USSD prompt on your Econet number",
    icon:        <Smartphone className="h-6 w-6" />,
    color:       "text-green-600 bg-green-50",
    requiresMobile: true,
  },
  {
    id:          "ONEMONEY" as PaymentMethod,
    label:       "OneMoney",
    description: "Pay via USSD prompt on your NetOne number",
    icon:        <Smartphone className="h-6 w-6" />,
    color:       "text-orange-600 bg-orange-50",
    requiresMobile: true,
  },
  {
    id:          "CASH" as PaymentMethod,
    label:       "Cash on Delivery",
    description: "Pay cash when your order arrives",
    icon:        <Banknote className="h-6 w-6" />,
    color:       "text-neutral-600 bg-neutral-100",
    requiresMobile: false,
  },
] as const;

// ─── Payment status poller ────────────────────────────────────────────────────

function PaymentStatusPoller({
  orderId, method, redirectUrl, onConfirmed, onFailed,
}: {
  orderId: string;
  method: string;
  redirectUrl?: string;
  onConfirmed: () => void;
  onFailed: () => void;
}) {
  const pollCount = useRef(0);
  const maxPolls  = 40; // ~2 minutes at 3s interval

  const { data } = useQuery({
    queryKey: ["payment-status", orderId],
    queryFn:  () => paymentApi.getStatus(orderId),
    refetchInterval: 3000,
    enabled: true,
  });

  const status = (data as any)?.data?.status;

  useEffect(() => {
    if (status === "PAID") onConfirmed();
    if (status === "FAILED" || status === "CANCELLED") onFailed();
    pollCount.current++;
    if (pollCount.current >= maxPolls) onFailed();
  }, [status, onConfirmed, onFailed]);

  return (
    <div className="card p-8 text-center">
      {method === "PAYNOW" && redirectUrl ? (
        <>
          <div className="h-16 w-16 rounded-2xl bg-blue-50 flex items-center justify-center mx-auto mb-4">
            <CreditCard className="h-8 w-8 text-blue-600" />
          </div>
          <h3 className="text-display-sm text-neutral-900 mb-2">Complete Payment</h3>
          <p className="text-neutral-500 text-sm mb-6">
            You'll be redirected to Paynow to complete your card payment securely.
          </p>
          <a
            href={redirectUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="btn-lg btn-primary inline-flex mb-4"
          >
            Open Paynow <CreditCard className="h-4 w-4" />
          </a>
          <p className="text-xs text-neutral-400">
            This page will automatically update when payment is confirmed.
          </p>
        </>
      ) : (
        <>
          <div className="relative h-16 w-16 mx-auto mb-4">
            <div className="h-16 w-16 rounded-full border-4 border-brand-100 border-t-brand-600 animate-spin" />
          </div>
          <h3 className="text-display-sm text-neutral-900 mb-2">
            {method === "ECOCASH" || method === "ONEMONEY"
              ? "Check Your Phone"
              : "Processing Payment"}
          </h3>
          <p className="text-neutral-500 text-sm">
            {method === "ECOCASH" || method === "ONEMONEY"
              ? "A USSD prompt has been sent to your phone. Approve the payment to continue."
              : "Waiting for payment confirmation…"}
          </p>
        </>
      )}
    </div>
  );
}

// ─── Main Payment Page ────────────────────────────────────────────────────────

type PageState = "select" | "processing" | "success" | "failed";

export default function PaymentPage() {
  const router      = useRouter();
  const searchParams = useSearchParams();
  const orderId     = searchParams.get("order_id") ?? "";

  const [selected, setSelected]     = useState<PaymentMethod>("PAYNOW");
  const [mobileNum, setMobileNum]   = useState("+263");
  const [pageState, setPageState]   = useState<PageState>("select");
  const [redirectUrl, setRedirectUrl] = useState("");
  const [paymentId, setPaymentId]   = useState("");

  // Load order details for amount display
  const { data: orderData } = useQuery({
    queryKey: ["order", orderId],
    queryFn:  () => orderApi.getMyOrder(orderId),
    enabled:  !!orderId,
  });
  const order = (orderData as any)?.data;

  const selectedMethod = METHODS.find((m) => m.id === selected)!;

  const initiateMutation = useMutation({
    mutationFn: () => paymentApi.initiate({
      order_id:      orderId,
      method:        selected,
      mobile_number: selectedMethod.requiresMobile ? mobileNum : undefined,
      return_url:    `${window.location.origin}/payment/return`,
    }),
    onSuccess: (res) => {
      const payment = (res as any).data;
      setPaymentId(payment.id);
      setRedirectUrl(payment.paynow_redirect_url || "");
      setPageState("processing");
    },
    onError: (err: any) => {
      toast.error(err.message || "Failed to initiate payment.");
    },
  });

  const retryMutation = useMutation({
    mutationFn: () => paymentApi.retry(paymentId),
    onSuccess: (res) => {
      const payment = (res as any).data;
      setRedirectUrl(payment.paynow_redirect_url || "");
      setPageState("processing");
      toast.success("Payment retry initiated.");
    },
    onError: (err: any) => toast.error(err.message || "Retry failed."),
  });

  return (
    <div className="container-app py-8 max-w-lg">
      {/* Back */}
      <button
        onClick={() => router.back()}
        className="flex items-center gap-2 text-neutral-500 hover:text-neutral-700 mb-6 transition-colors"
      >
        <ArrowLeft className="h-4 w-4" /> Back to order
      </button>

      {/* Order summary */}
      {order && (
        <div className="card p-4 mb-6">
          <div className="flex justify-between items-center">
            <div>
              <p className="text-sm font-medium text-neutral-900">Order {order.reference}</p>
              <p className="text-xs text-neutral-500 mt-0.5">{order.farmer_name}</p>
            </div>
            <p className="text-xl font-display font-bold text-brand-700">
              ${Number(order.total_amount).toFixed(2)}
            </p>
          </div>
        </div>
      )}

      <AnimatePresence mode="wait">
        {/* ── Method Selection ── */}
        {pageState === "select" && (
          <motion.div key="select" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
            <h1 className="text-display-md text-neutral-900 mb-6">Choose Payment Method</h1>

            <div className="space-y-3 mb-6">
              {METHODS.map((method) => (
                <button
                  key={method.id}
                  onClick={() => setSelected(method.id)}
                  className={`w-full flex items-start gap-4 p-4 rounded-2xl border-2 text-left transition-all
                    ${selected === method.id
                      ? "border-brand-500 bg-brand-50/50"
                      : "border-neutral-200 hover:border-neutral-300 bg-white"}`}
                >
                  <div className={`h-10 w-10 rounded-xl flex items-center justify-center shrink-0 ${method.color}`}>
                    {method.icon}
                  </div>
                  <div className="flex-1 min-w-0">
                    <p className="font-semibold text-neutral-900 text-sm">{method.label}</p>
                    <p className="text-xs text-neutral-500 mt-0.5">{method.description}</p>
                  </div>
                  <div className={`h-5 w-5 rounded-full border-2 shrink-0 mt-0.5 flex items-center justify-center
                    ${selected === method.id ? "border-brand-500 bg-brand-500" : "border-neutral-200"}`}>
                    {selected === method.id && <div className="h-2 w-2 rounded-full bg-white" />}
                  </div>
                </button>
              ))}
            </div>

            {/* Mobile number input */}
            {selectedMethod.requiresMobile && (
              <motion.div
                initial={{ opacity: 0, height: 0 }}
                animate={{ opacity: 1, height: "auto" }}
                className="mb-6"
              >
                <label className="block text-sm font-medium text-neutral-700 mb-1.5">
                  {selected === "ECOCASH" ? "Econet" : "NetOne"} Mobile Number
                </label>
                <input
                  value={mobileNum}
                  onChange={(e) => {
                    const v = e.target.value;
                    if (v.startsWith("+263")) setMobileNum(v);
                  }}
                  type="tel"
                  maxLength={13}
                  placeholder="+263771234567"
                  className="input"
                />
                <p className="text-xs text-neutral-400 mt-1">
                  You will receive a USSD prompt on this number
                </p>
              </motion.div>
            )}

            {/* Security note */}
            <div className="flex items-center gap-2 text-xs text-neutral-500 mb-6">
              <Shield className="h-4 w-4 text-brand-600 shrink-0" />
              Payments are processed securely via Paynow Zimbabwe
            </div>

            <button
              onClick={() => initiateMutation.mutate()}
              disabled={initiateMutation.isPending || (selectedMethod.requiresMobile && mobileNum.length < 13)}
              className="btn-lg btn-primary w-full"
            >
              {initiateMutation.isPending
                ? <><Loader2 className="h-4 w-4 animate-spin" /> Processing…</>
                : <>Pay ${order ? Number(order.total_amount).toFixed(2) : "…"}</>}
            </button>
          </motion.div>
        )}

        {/* ── Processing ── */}
        {pageState === "processing" && (
          <motion.div key="processing" initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
            <PaymentStatusPoller
              orderId={orderId}
              method={selected}
              redirectUrl={redirectUrl}
              onConfirmed={() => setPageState("success")}
              onFailed={() => setPageState("failed")}
            />
          </motion.div>
        )}

        {/* ── Success ── */}
        {pageState === "success" && (
          <motion.div
            key="success"
            initial={{ opacity: 0, scale: 0.95 }}
            animate={{ opacity: 1, scale: 1 }}
            className="card p-10 text-center"
          >
            <motion.div
              initial={{ scale: 0 }}
              animate={{ scale: 1 }}
              transition={{ delay: 0.1, type: "spring" }}
              className="h-20 w-20 rounded-full bg-success-light flex items-center justify-center mx-auto mb-6"
            >
              <CheckCircle2 className="h-10 w-10 text-success" />
            </motion.div>
            <h2 className="text-display-md text-neutral-900 mb-2">Payment Confirmed!</h2>
            <p className="text-neutral-500 text-sm mb-8">
              Your order has been confirmed and the farmer has been notified.
            </p>
            <button
              onClick={() => router.replace(`/orders/${orderId}`)}
              className="btn-lg btn-primary w-full"
            >
              Track Your Order
            </button>
          </motion.div>
        )}

        {/* ── Failed ── */}
        {pageState === "failed" && (
          <motion.div
            key="failed"
            initial={{ opacity: 0, scale: 0.95 }}
            animate={{ opacity: 1, scale: 1 }}
            className="card p-10 text-center"
          >
            <div className="h-20 w-20 rounded-full bg-error-light flex items-center justify-center mx-auto mb-6">
              <XCircle className="h-10 w-10 text-error" />
            </div>
            <h2 className="text-display-md text-neutral-900 mb-2">Payment Failed</h2>
            <p className="text-neutral-500 text-sm mb-8">
              Something went wrong. Please try again or choose a different payment method.
            </p>
            <div className="space-y-3">
              <button
                onClick={() => retryMutation.mutate()}
                disabled={retryMutation.isPending}
                className="btn-lg btn-primary w-full"
              >
                {retryMutation.isPending
                  ? <Loader2 className="h-4 w-4 animate-spin" />
                  : <><RefreshCw className="h-4 w-4" /> Retry Payment</>}
              </button>
              <button
                onClick={() => setPageState("select")}
                className="btn-lg btn-secondary w-full"
              >
                Choose Different Method
              </button>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
