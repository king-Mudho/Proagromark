"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { motion } from "framer-motion";
import { ArrowLeft, Loader2, Mail, Phone, ShieldCheck } from "lucide-react";
import toast from "react-hot-toast";
import { authApi } from "@/lib/api/auth.api";
import { useAuth } from "@/hooks/useAuth";

export default function VerifyPhonePage() {
  const searchParams = useSearchParams();
  const email = searchParams.get("email") ?? "";
  const phone = searchParams.get("phone") ?? "";
  const [code, setCode] = useState(["", "", "", "", "", ""]);
  const [isResending, setIsResending] = useState(false);
  const { verifyPhone } = useAuth();

  const identifier = useMemo(() => {
    if (phone) return { label: phone, icon: Phone };
    return { label: email || "your account", icon: Mail };
  }, [email, phone]);

  const IdentifierIcon = identifier.icon;
  const joinedCode = code.join("");

  function updateDigit(index: number, value: string) {
    if (!/^\d?$/.test(value)) return;
    const next = [...code];
    next[index] = value;
    setCode(next);
    if (value && index < 5) {
      document.getElementById(`verify-code-${index + 1}`)?.focus();
    }
  }

  function handleKeyDown(index: number, event: React.KeyboardEvent<HTMLInputElement>) {
    if (event.key === "Backspace" && !code[index] && index > 0) {
      document.getElementById(`verify-code-${index - 1}`)?.focus();
    }
  }

  async function handleVerify(event: React.FormEvent) {
    event.preventDefault();
    if (joinedCode.length !== 6) {
      toast.error("Enter the 6-digit verification code.");
      return;
    }
    verifyPhone.mutate({
      ...(phone ? { phone } : { email }),
      code: joinedCode,
    });
  }

  async function handleResend() {
    if (!email && !phone) {
      toast.error("Missing account details. Please register again or sign in.");
      return;
    }

    setIsResending(true);
    try {
      await authApi.requestOTP({
        ...(phone ? { phone } : { email }),
        purpose: "PHONE_VERIFY",
      });
      toast.success("A new verification code has been sent.");
    } catch (err: any) {
      toast.error(err.message || "Could not resend verification code.");
    } finally {
      setIsResending(false);
    }
  }

  return (
    <div className="min-h-screen bg-[radial-gradient(circle_at_top_left,#dcfce7,transparent_32%),linear-gradient(180deg,#ffffff,#f7faf8)] px-4 py-10">
      <div className="mx-auto flex min-h-[calc(100vh-5rem)] max-w-md items-center">
        <motion.div
          initial={{ opacity: 0, y: 14 }}
          animate={{ opacity: 1, y: 0 }}
          className="w-full"
        >
          <Link href="/auth/register" className="mb-6 inline-flex items-center gap-2 text-sm font-medium text-neutral-500 hover:text-brand-700">
            <ArrowLeft className="h-4 w-4" />
            Back to registration
          </Link>

          <div className="rounded-2xl border border-neutral-100 bg-white p-8 shadow-card">
            <div className="mb-6 flex h-14 w-14 items-center justify-center rounded-2xl bg-brand-50 text-brand-700">
              <ShieldCheck className="h-7 w-7" />
            </div>

            <h1 className="text-display-md text-neutral-900">Verify your phone</h1>
            <p className="mt-2 text-sm leading-6 text-neutral-500">
              Enter the 6-digit code sent to confirm {identifier.label}.
            </p>

            <div className="mt-5 flex items-center gap-3 rounded-xl bg-neutral-50 px-4 py-3 text-sm text-neutral-700">
              <IdentifierIcon className="h-4 w-4 text-brand-600" />
              <span className="truncate font-medium">{identifier.label}</span>
            </div>

            <form onSubmit={handleVerify} className="mt-7 space-y-6">
              <div className="grid grid-cols-6 gap-2">
                {code.map((digit, index) => (
                  <input
                    key={index}
                    id={`verify-code-${index}`}
                    value={digit}
                    onChange={(event) => updateDigit(index, event.target.value)}
                    onKeyDown={(event) => handleKeyDown(index, event)}
                    maxLength={1}
                    inputMode="numeric"
                    className="h-12 rounded-xl border border-neutral-200 bg-white text-center text-lg font-bold text-neutral-900 transition-colors focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-500/20"
                  />
                ))}
              </div>

              <button
                type="submit"
                disabled={joinedCode.length !== 6 || verifyPhone.isPending}
                className="btn-md btn-primary w-full"
              >
                {verifyPhone.isPending && <Loader2 className="h-4 w-4 animate-spin" />}
                Verify account
              </button>
            </form>

            <div className="mt-5 flex items-center justify-between gap-3 text-sm">
              <span className="text-neutral-500">Did not receive it?</span>
              <button
                type="button"
                onClick={handleResend}
                disabled={isResending}
                className="font-semibold text-brand-700 hover:text-brand-800 disabled:opacity-50"
              >
                {isResending ? "Sending..." : "Resend code"}
              </button>
            </div>
          </div>
        </motion.div>
      </div>
    </div>
  );
}
