"use client";

import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import Link from "next/link";
import { motion } from "framer-motion";
import { Eye, EyeOff, Loader2, Leaf, Tractor, ShoppingBag, Truck } from "lucide-react";
import { useAuth } from "@/hooks/useAuth";

// ─── Schema ───────────────────────────────────────────────────────────────────

const schema = z.object({
  first_name:       z.string().min(2, "First name is required"),
  last_name:        z.string().min(2, "Last name is required"),
  email:            z.string().email("Enter a valid email"),
  phone:            z.string().regex(/^\+2637[1-9]\d{7}$/, "Enter a valid Zimbabwean number (+263...)"),
  password:         z.string()
    .min(8, "At least 8 characters")
    .regex(/[A-Z]/, "Must contain an uppercase letter")
    .regex(/\d/, "Must contain a number"),
  confirm_password: z.string(),
  role:             z.enum(["FARMER", "CUSTOMER", "DRIVER"]),
}).refine((d) => d.password === d.confirm_password, {
  message: "Passwords do not match",
  path: ["confirm_password"],
});

type FormValues = z.infer<typeof schema>;

// ─── Role options ─────────────────────────────────────────────────────────────

const ROLES = [
  {
    value:       "CUSTOMER" as const,
    label:       "Customer",
    description: "Buy fresh produce from local farmers",
    icon:        ShoppingBag,
  },
  {
    value:       "FARMER" as const,
    label:       "Farmer",
    description: "Sell your harvest directly to customers",
    icon:        Tractor,
  },
  {
    value:       "DRIVER" as const,
    label:       "Driver",
    description: "Deliver orders and earn income",
    icon:        Truck,
  },
] as const;

// ─── Component ────────────────────────────────────────────────────────────────

export default function RegisterPage() {
  const [showPass, setShowPass]         = useState(false);
  const [showConfirm, setShowConfirm]   = useState(false);
  const { register: registerMutation }  = useAuth();

  const {
    register,
    handleSubmit,
    watch,
    setValue,
    formState: { errors },
  } = useForm<FormValues>({
    resolver:      zodResolver(schema),
    defaultValues: { role: "CUSTOMER" },
  });

  const selectedRole = watch("role");

  const onSubmit = (data: FormValues) => registerMutation.mutate(data);

  return (
    <div className="min-h-screen bg-neutral-50 py-12 px-4">
      <div className="mx-auto max-w-lg">

        {/* Header */}
        <div className="text-center mb-8">
          <div className="inline-flex items-center justify-center h-12 w-12 rounded-2xl bg-brand-600 mb-4">
            <Leaf className="h-6 w-6 text-white" />
          </div>
          <h1 className="text-display-md text-neutral-900">Create your account</h1>
          <p className="text-neutral-500 text-sm mt-2">Join Zimbabwe's agricultural marketplace</p>
        </div>

        <div className="card p-8">

          {/* Role selector */}
          <div className="mb-6">
            <p className="text-sm font-medium text-neutral-700 mb-3">I am a…</p>
            <div className="grid grid-cols-3 gap-3">
              {ROLES.map(({ value, label, description, icon: Icon }) => (
                <button
                  key={value}
                  type="button"
                  onClick={() => setValue("role", value)}
                  className={`relative p-3 rounded-xl border-2 text-left transition-all ${
                    selectedRole === value
                      ? "border-brand-500 bg-brand-50"
                      : "border-neutral-200 bg-white hover:border-neutral-300"
                  }`}
                >
                  <Icon className={`h-5 w-5 mb-2 ${selectedRole === value ? "text-brand-600" : "text-neutral-400"}`} />
                  <div className={`text-sm font-semibold ${selectedRole === value ? "text-brand-700" : "text-neutral-700"}`}>
                    {label}
                  </div>
                  <div className="text-xs text-neutral-400 mt-0.5 leading-tight">{description}</div>
                  {selectedRole === value && (
                    <div className="absolute top-2 right-2 h-2 w-2 rounded-full bg-brand-500" />
                  )}
                </button>
              ))}
            </div>
          </div>

          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
            {/* Name */}
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium text-neutral-700 mb-1.5">First name</label>
                <input {...register("first_name")} className={`input ${errors.first_name ? "input-error" : ""}`} placeholder="Tendai" />
                {errors.first_name && <p className="text-error text-xs mt-1">{errors.first_name.message}</p>}
              </div>
              <div>
                <label className="block text-sm font-medium text-neutral-700 mb-1.5">Last name</label>
                <input {...register("last_name")} className={`input ${errors.last_name ? "input-error" : ""}`} placeholder="Moyo" />
                {errors.last_name && <p className="text-error text-xs mt-1">{errors.last_name.message}</p>}
              </div>
            </div>

            {/* Email */}
            <div>
              <label className="block text-sm font-medium text-neutral-700 mb-1.5">Email address</label>
              <input {...register("email")} type="email" className={`input ${errors.email ? "input-error" : ""}`} placeholder="you@example.com" />
              {errors.email && <p className="text-error text-xs mt-1">{errors.email.message}</p>}
            </div>

            {/* Phone */}
            <div>
              <label className="block text-sm font-medium text-neutral-700 mb-1.5">Phone number</label>
              <input {...register("phone")} type="tel" className={`input ${errors.phone ? "input-error" : ""}`} placeholder="+263771234567" />
              {errors.phone && <p className="text-error text-xs mt-1">{errors.phone.message}</p>}
            </div>

            {/* Password */}
            <div>
              <label className="block text-sm font-medium text-neutral-700 mb-1.5">Password</label>
              <div className="relative">
                <input
                  {...register("password")}
                  type={showPass ? "text" : "password"}
                  className={`input pr-10 ${errors.password ? "input-error" : ""}`}
                  placeholder="Min 8 chars, 1 uppercase, 1 number"
                />
                <button type="button" onClick={() => setShowPass(!showPass)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-neutral-400">
                  {showPass ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
              {errors.password && <p className="text-error text-xs mt-1">{errors.password.message}</p>}
            </div>

            {/* Confirm password */}
            <div>
              <label className="block text-sm font-medium text-neutral-700 mb-1.5">Confirm password</label>
              <div className="relative">
                <input
                  {...register("confirm_password")}
                  type={showConfirm ? "text" : "password"}
                  className={`input pr-10 ${errors.confirm_password ? "input-error" : ""}`}
                  placeholder="Repeat your password"
                />
                <button type="button" onClick={() => setShowConfirm(!showConfirm)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-neutral-400">
                  {showConfirm ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
              {errors.confirm_password && <p className="text-error text-xs mt-1">{errors.confirm_password.message}</p>}
            </div>

            <button type="submit" disabled={registerMutation.isPending} className="btn-md btn-primary w-full mt-6">
              {registerMutation.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
              Create account
            </button>
          </form>
        </div>

        <p className="text-center text-sm text-neutral-500 mt-6">
          Already have an account?{" "}
          <Link href="/auth/login" className="text-brand-600 font-medium hover:text-brand-700">Sign in</Link>
        </p>
      </div>
    </div>
  );
}
