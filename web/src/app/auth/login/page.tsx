"use client";

import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import Link from "next/link";
import { motion, AnimatePresence } from "framer-motion";
import { Phone, Mail, Eye, EyeOff, Loader2, Leaf } from "lucide-react";
import { useAuth } from "@/hooks/useAuth";

// ─── Schemas ──────────────────────────────────────────────────────────────────

const phoneSchema = z.object({
  phone: z
    .string()
    .regex(/^\+2637[1-9]\d{7}$/, "Enter a valid Zimbabwean number (+263...)"),
});

const emailSchema = z.object({
  email:    z.string().email("Enter a valid email address"),
  password: z.string().min(1, "Password is required"),
});

type PhoneForm = z.infer<typeof phoneSchema>;
type EmailForm = z.infer<typeof emailSchema>;

// ─── Component ────────────────────────────────────────────────────────────────

export default function LoginPage() {
  const [mode, setMode]         = useState<"phone" | "email">("phone");
  const [showPass, setShowPass] = useState(false);
  const [phoneStep, setPhoneStep] = useState<"init" | "otp">("init");
  const [sentPhone, setSentPhone] = useState("");
  const [otp, setOtp]           = useState(["", "", "", "", "", ""]);

  const {
    loginEmail,
    loginPhoneInitiate,
    loginPhoneComplete,
  } = useAuth();

  // Phone form
  const phoneForm = useForm<PhoneForm>({ resolver: zodResolver(phoneSchema) });
  // Email form
  const emailForm = useForm<EmailForm>({ resolver: zodResolver(emailSchema) });

  // ─── Phone login step 1 ─────────────────────────────────────────────────────
  async function handlePhoneInitiate(data: PhoneForm) {
    await loginPhoneInitiate.mutateAsync({ phone: data.phone });
    setSentPhone(data.phone);
    setPhoneStep("otp");
  }

  // ─── Phone login step 2 ─────────────────────────────────────────────────────
  async function handleOTPSubmit(e: React.FormEvent) {
    e.preventDefault();
    const code = otp.join("");
    if (code.length !== 6) return;
    await loginPhoneComplete.mutateAsync({
      phone:   sentPhone,
      code,
      purpose: "LOGIN",
    });
  }

  // ─── OTP input handler ──────────────────────────────────────────────────────
  function handleOtpChange(index: number, value: string) {
    if (!/^\d?$/.test(value)) return;
    const next = [...otp];
    next[index] = value;
    setOtp(next);
    if (value && index < 5) {
      document.getElementById(`otp-${index + 1}`)?.focus();
    }
  }

  function handleOtpKeyDown(index: number, e: React.KeyboardEvent) {
    if (e.key === "Backspace" && !otp[index] && index > 0) {
      document.getElementById(`otp-${index - 1}`)?.focus();
    }
  }

  return (
    <div className="min-h-screen bg-neutral-50 flex">
      {/* ── Left panel (desktop hero) ── */}
      <div className="hidden lg:flex lg:w-1/2 bg-gradient-hero flex-col justify-between p-12">
        <div className="flex items-center gap-3">
          <div className="h-10 w-10 rounded-xl bg-white/20 flex items-center justify-center">
            <Leaf className="h-5 w-5 text-white" />
          </div>
          <span className="font-display text-xl font-semibold text-white">Proagromark</span>
        </div>

        <div>
          <h1 className="text-display-xl text-white mb-6 max-w-md">
            Connecting Zimbabwe's farmers to the world.
          </h1>
          <p className="text-brand-200 text-lg max-w-sm leading-relaxed">
            Fresh produce, fair prices, and reliable delivery — directly from the farm.
          </p>
        </div>

        <div className="grid grid-cols-3 gap-4">
          {[
            { label: "Farmers", value: "1,200+" },
            { label: "Products", value: "8,500+" },
            { label: "Deliveries", value: "45,000+" },
          ].map((stat) => (
            <div key={stat.label} className="bg-white/10 rounded-2xl p-4 backdrop-blur-sm">
              <div className="text-display-sm text-white">{stat.value}</div>
              <div className="text-brand-200 text-sm mt-1">{stat.label}</div>
            </div>
          ))}
        </div>
      </div>

      {/* ── Right panel (form) ── */}
      <div className="flex-1 flex items-center justify-center px-6 py-12">
        <div className="w-full max-w-md">

          {/* Logo (mobile) */}
          <div className="lg:hidden flex items-center gap-2 mb-8">
            <div className="h-9 w-9 rounded-xl bg-brand-600 flex items-center justify-center">
              <Leaf className="h-4 w-4 text-white" />
            </div>
            <span className="font-display text-lg font-semibold text-neutral-900">Proagromark</span>
          </div>

          <h2 className="text-display-md text-neutral-900 mb-2">Welcome back</h2>
          <p className="text-neutral-500 text-sm mb-8">Sign in to your account</p>

          {/* Mode toggle */}
          <div className="flex gap-1 bg-neutral-100 rounded-xl p-1 mb-8">
            {(["phone", "email"] as const).map((m) => (
              <button
                key={m}
                onClick={() => { setMode(m); setPhoneStep("init"); setOtp(["","","","","",""]); }}
                className={`flex-1 flex items-center justify-center gap-2 py-2 rounded-lg text-sm font-medium transition-all ${
                  mode === m
                    ? "bg-white text-neutral-900 shadow-card"
                    : "text-neutral-500 hover:text-neutral-700"
                }`}
              >
                {m === "phone" ? <Phone className="h-4 w-4" /> : <Mail className="h-4 w-4" />}
                {m === "phone" ? "Phone" : "Email"}
              </button>
            ))}
          </div>

          <AnimatePresence mode="wait">
            {/* ── Phone mode ── */}
            {mode === "phone" && phoneStep === "init" && (
              <motion.form
                key="phone-init"
                initial={{ opacity: 0, x: -10 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: 10 }}
                onSubmit={phoneForm.handleSubmit(handlePhoneInitiate)}
                className="space-y-5"
              >
                <div>
                  <label className="block text-sm font-medium text-neutral-700 mb-1.5">
                    Phone number
                  </label>
                  <input
                    {...phoneForm.register("phone")}
                    className={`input ${phoneForm.formState.errors.phone ? "input-error" : ""}`}
                    placeholder="+263771234567"
                    type="tel"
                  />
                  {phoneForm.formState.errors.phone && (
                    <p className="text-error text-xs mt-1">{phoneForm.formState.errors.phone.message}</p>
                  )}
                </div>

                <button
                  type="submit"
                  disabled={loginPhoneInitiate.isPending}
                  className="btn-md btn-primary w-full"
                >
                  {loginPhoneInitiate.isPending ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : null}
                  Send OTP
                </button>
              </motion.form>
            )}

            {/* ── OTP entry ── */}
            {mode === "phone" && phoneStep === "otp" && (
              <motion.form
                key="phone-otp"
                initial={{ opacity: 0, x: 10 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: -10 }}
                onSubmit={handleOTPSubmit}
                className="space-y-6"
              >
                <div>
                  <p className="text-sm text-neutral-600 mb-1">
                    Enter the 6-digit code sent to
                  </p>
                  <p className="font-semibold text-neutral-900">{sentPhone}</p>
                </div>

                <div className="flex gap-3 justify-between">
                  {otp.map((digit, i) => (
                    <input
                      key={i}
                      id={`otp-${i}`}
                      value={digit}
                      onChange={(e) => handleOtpChange(i, e.target.value)}
                      onKeyDown={(e) => handleOtpKeyDown(i, e)}
                      maxLength={1}
                      inputMode="numeric"
                      className={`w-12 h-14 text-center text-xl font-bold rounded-xl border-2 transition-colors focus:outline-none
                        ${digit ? "border-brand-500 bg-brand-50" : "border-neutral-200 bg-white"}
                        focus:border-brand-500`}
                    />
                  ))}
                </div>

                <button
                  type="submit"
                  disabled={otp.join("").length < 6 || loginPhoneComplete.isPending}
                  className="btn-md btn-primary w-full"
                >
                  {loginPhoneComplete.isPending ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : null}
                  Verify & Login
                </button>

                <button
                  type="button"
                  onClick={() => { setPhoneStep("init"); setOtp(["","","","","",""]); }}
                  className="btn-md btn-ghost w-full text-neutral-500"
                >
                  ← Change number
                </button>
              </motion.form>
            )}

            {/* ── Email mode ── */}
            {mode === "email" && (
              <motion.form
                key="email"
                initial={{ opacity: 0, x: 10 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: -10 }}
                onSubmit={emailForm.handleSubmit((d) => loginEmail.mutate(d))}
                className="space-y-5"
              >
                <div>
                  <label className="block text-sm font-medium text-neutral-700 mb-1.5">
                    Email address
                  </label>
                  <input
                    {...emailForm.register("email")}
                    className={`input ${emailForm.formState.errors.email ? "input-error" : ""}`}
                    placeholder="you@example.com"
                    type="email"
                    autoComplete="email"
                  />
                  {emailForm.formState.errors.email && (
                    <p className="text-error text-xs mt-1">{emailForm.formState.errors.email.message}</p>
                  )}
                </div>

                <div>
                  <div className="flex justify-between mb-1.5">
                    <label className="block text-sm font-medium text-neutral-700">
                      Password
                    </label>
                    <Link href="/auth/forgot-password" className="text-xs text-brand-600 hover:text-brand-700">
                      Forgot password?
                    </Link>
                  </div>
                  <div className="relative">
                    <input
                      {...emailForm.register("password")}
                      type={showPass ? "text" : "password"}
                      className={`input pr-10 ${emailForm.formState.errors.password ? "input-error" : ""}`}
                      placeholder="••••••••"
                      autoComplete="current-password"
                    />
                    <button
                      type="button"
                      onClick={() => setShowPass(!showPass)}
                      className="absolute right-3 top-1/2 -translate-y-1/2 text-neutral-400 hover:text-neutral-600"
                    >
                      {showPass ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                    </button>
                  </div>
                  {emailForm.formState.errors.password && (
                    <p className="text-error text-xs mt-1">{emailForm.formState.errors.password.message}</p>
                  )}
                </div>

                <button
                  type="submit"
                  disabled={loginEmail.isPending}
                  className="btn-md btn-primary w-full"
                >
                  {loginEmail.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
                  Sign in
                </button>
              </motion.form>
            )}
          </AnimatePresence>

          <p className="text-center text-sm text-neutral-500 mt-8">
            Don't have an account?{" "}
            <Link href="/auth/register" className="text-brand-600 font-medium hover:text-brand-700">
              Sign up
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}
