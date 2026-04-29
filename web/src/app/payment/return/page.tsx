"use client";

/**
 * app/payment/return/page.tsx
 * Paynow redirect-back handler.
 *
 * When Paynow completes (success or failure) it redirects the browser to:
 *   https://proagromark.com/payment/return?reference=PAM-xxx&status=Paid
 *
 * This page reads the query params, polls the backend for final status,
 * then redirects to the order page.
 */

import { useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { CheckCircle2, XCircle, Loader2, ArrowRight } from "lucide-react";
import Link from "next/link";
import { paymentApi } from "@/lib/api/payment.api";

type ReturnStatus = "checking" | "paid" | "failed" | "unknown";

export default function PaymentReturnPage() {
  const router        = useRouter();
  const searchParams  = useSearchParams();
  const reference     = searchParams.get("reference") ?? "";
  const paynowStatus  = searchParams.get("status")    ?? "";
  const orderId       = searchParams.get("order_id")  ?? "";

  const [status, setStatus] = useState<ReturnStatus>("checking");
  const [attempts, setAttempts] = useState(0);

  // Poll backend to confirm payment status (max 10 polls × 3s = 30s)
  const { data } = useQuery({
    queryKey: ["payment-return-poll", orderId],
    queryFn:  () => paymentApi.getStatus(orderId),
    enabled:  !!orderId && status === "checking",
    refetchInterval: status === "checking" ? 3_000 : false,
    refetchIntervalInBackground: true,
  });

  useEffect(() => {
    if (!data) return;
    const paymentStatus = (data as any)?.data?.status;
    setAttempts((a) => a + 1);

    if (paymentStatus === "PAID") {
      setStatus("paid");
      // Auto-redirect to order detail after 3 seconds
      setTimeout(() => {
        if (orderId) router.replace(`/orders/${orderId}`);
        else         router.replace("/orders");
      }, 3_000);
    } else if (paymentStatus === "FAILED" || paymentStatus === "CANCELLED") {
      setStatus("failed");
    } else if (attempts >= 10) {
      // Timeout — treat paynow response as ground truth
      setStatus(paynowStatus.toLowerCase() === "paid" ? "paid" : "unknown");
    }
  }, [data, attempts, orderId, paynowStatus, router]);

  // ── Paid ──────────────────────────────────────────────────────────────────
  if (status === "paid") {
    return (
      <div className="min-h-screen bg-neutral-50 flex items-center justify-center p-6">
        <motion.div
          initial={{ scale: 0.9, opacity: 0 }}
          animate={{ scale: 1,   opacity: 1 }}
          className="card max-w-sm w-full p-10 text-center"
        >
          <div className="h-20 w-20 rounded-full bg-success-light flex items-center justify-center mx-auto mb-6">
            <CheckCircle2 className="h-10 w-10 text-success" />
          </div>
          <h1 className="text-display-sm text-neutral-900 mb-2">Payment Successful!</h1>
          <p className="text-neutral-500 text-sm mb-8">
            Your order has been confirmed. The farmer has been notified.
          </p>
          {reference && (
            <p className="text-xs text-neutral-400 mb-6 font-mono">Ref: {reference}</p>
          )}
          <p className="text-xs text-neutral-400 mb-4">Redirecting to your order…</p>
          <Link href={orderId ? `/orders/${orderId}` : "/orders"}
            className="btn-md btn-primary w-full gap-2">
            View Order <ArrowRight className="h-4 w-4" />
          </Link>
        </motion.div>
      </div>
    );
  }

  // ── Failed ────────────────────────────────────────────────────────────────
  if (status === "failed") {
    return (
      <div className="min-h-screen bg-neutral-50 flex items-center justify-center p-6">
        <motion.div
          initial={{ scale: 0.9, opacity: 0 }}
          animate={{ scale: 1,   opacity: 1 }}
          className="card max-w-sm w-full p-10 text-center"
        >
          <div className="h-20 w-20 rounded-full bg-error-light flex items-center justify-center mx-auto mb-6">
            <XCircle className="h-10 w-10 text-error" />
          </div>
          <h1 className="text-display-sm text-neutral-900 mb-2">Payment Failed</h1>
          <p className="text-neutral-500 text-sm mb-8">
            Your payment could not be processed. Your order is still saved — you can try again.
          </p>
          <div className="flex flex-col gap-3">
            <Link href={orderId ? `/payment?order_id=${orderId}` : "/orders"}
              className="btn-md btn-primary w-full">
              Try Again
            </Link>
            <Link href="/orders" className="btn-md btn-secondary w-full">
              View Orders
            </Link>
          </div>
        </motion.div>
      </div>
    );
  }

  // ── Unknown (timeout) ─────────────────────────────────────────────────────
  if (status === "unknown") {
    return (
      <div className="min-h-screen bg-neutral-50 flex items-center justify-center p-6">
        <div className="card max-w-sm w-full p-10 text-center">
          <h1 className="text-display-sm text-neutral-900 mb-2">Payment Status Unclear</h1>
          <p className="text-neutral-500 text-sm mb-8">
            We couldn't confirm your payment status automatically.
            Please check your orders or contact support.
          </p>
          <div className="flex flex-col gap-3">
            <Link href="/orders" className="btn-md btn-primary w-full">View Orders</Link>
            <Link href="/notifications" className="btn-md btn-secondary w-full">Check Notifications</Link>
          </div>
        </div>
      </div>
    );
  }

  // ── Checking (default) ────────────────────────────────────────────────────
  return (
    <div className="min-h-screen bg-neutral-50 flex items-center justify-center p-6">
      <div className="card max-w-sm w-full p-10 text-center">
        <div className="h-16 w-16 rounded-full bg-brand-50 flex items-center justify-center mx-auto mb-6">
          <Loader2 className="h-8 w-8 text-brand-600 animate-spin" />
        </div>
        <h1 className="text-display-sm text-neutral-900 mb-2">Confirming Payment…</h1>
        <p className="text-neutral-500 text-sm">
          Please wait while we verify your payment with Paynow.
        </p>
        {attempts > 0 && (
          <p className="text-xs text-neutral-400 mt-4">
            Checking… ({attempts}/10)
          </p>
        )}
      </div>
    </div>
  );
}
