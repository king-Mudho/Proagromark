"use client";

import { useState } from "react";
import { useForm, Controller } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { motion } from "framer-motion";
import { Loader2, ArrowLeft, Plus, X } from "lucide-react";
import toast from "react-hot-toast";
import { productApi } from "@/lib/api/product.api";

const UNITS = ["KG", "TONNE", "LITRE", "PIECE", "BUNDLE", "BAG", "BOX", "DOZEN", "CRATE"] as const;

const schema = z.object({
  name:                   z.string().min(3, "Name must be at least 3 characters"),
  description:            z.string().optional(),
  price:                  z.number({ invalid_type_error: "Enter a valid price" }).positive("Price must be positive"),
  compare_at_price:       z.number().positive().optional().nullable(),
  unit:                   z.enum(UNITS),
  stock_quantity:         z.number().int().min(0, "Stock cannot be negative"),
  minimum_order_quantity: z.number().int().min(1).default(1),
  maximum_order_quantity: z.number().int().positive().optional().nullable(),
  low_stock_threshold:    z.number().int().min(0).default(10),
  category_id:            z.string().uuid().optional().nullable(),
  is_organic:             z.boolean().default(false),
  origin_location:        z.string().optional(),
  tags:                   z.array(z.string()).default([]),
});

type FormValues = z.infer<typeof schema>;

export default function NewProductPage() {
  const router       = useRouter();
  const queryClient  = useQueryClient();
  const [tagInput, setTagInput] = useState("");

  const { data: catData } = useQuery({
    queryKey: ["categories"],
    queryFn:  () => productApi.listCategories(),
    staleTime: Infinity,
  });
  const categories = (catData as any)?.data ?? [];

  const {
    register, handleSubmit, control, watch, setValue,
    formState: { errors },
  } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      unit: "KG",
      stock_quantity: 0,
      minimum_order_quantity: 1,
      low_stock_threshold: 10,
      is_organic: false,
      tags: [],
    },
  });

  const tags = watch("tags");

  const mutation = useMutation({
    mutationFn: (data: FormValues) => {
      const payload = {
        ...data,
        price: data.price.toString(),
        compare_at_price: data.compare_at_price?.toString() ?? null,
      };
      return productApi.createProduct(payload as any);
    },
    onSuccess: (res) => {
      toast.success("Product created as draft. Add images and publish when ready.");
      queryClient.invalidateQueries({ queryKey: ["farmer", "products"] });
      router.push(`/dashboard/products/${(res as any).data.id}`);
    },
    onError: (err: any) => toast.error(err.message || "Failed to create product."),
  });

  function addTag(e: React.KeyboardEvent) {
    if (e.key === "Enter" || e.key === ",") {
      e.preventDefault();
      const tag = tagInput.trim().toLowerCase();
      if (tag && tags.length < 10 && !tags.includes(tag)) {
        setValue("tags", [...tags, tag]);
      }
      setTagInput("");
    }
  }

  return (
    <div className="container-app py-8 max-w-2xl">
      <div className="flex items-center gap-3 mb-8">
        <button onClick={() => router.back()} className="h-9 w-9 rounded-xl hover:bg-neutral-100 flex items-center justify-center text-neutral-500 transition-colors">
          <ArrowLeft className="h-5 w-5" />
        </button>
        <div>
          <h1 className="text-display-md text-neutral-900">New Product</h1>
          <p className="text-sm text-neutral-500">Products start as drafts — publish when ready</p>
        </div>
      </div>

      <form onSubmit={handleSubmit((d) => mutation.mutate(d))} className="space-y-6">

        {/* Basic Info */}
        <div className="card p-6 space-y-4">
          <h2 className="font-display font-semibold text-neutral-800">Basic Information</h2>

          <div>
            <label className="block text-sm font-medium text-neutral-700 mb-1.5">Product name *</label>
            <input {...register("name")} className={`input ${errors.name ? "input-error" : ""}`} placeholder="e.g. Fresh Tomatoes" />
            {errors.name && <p className="text-error text-xs mt-1">{errors.name.message}</p>}
          </div>

          <div>
            <label className="block text-sm font-medium text-neutral-700 mb-1.5">Description</label>
            <textarea {...register("description")} rows={4} className="input resize-none" placeholder="Describe your product — freshness, growing method, harvest date…" />
          </div>

          <div>
            <label className="block text-sm font-medium text-neutral-700 mb-1.5">Category</label>
            <select {...register("category_id")} className="input">
              <option value="">No category</option>
              {categories.map((cat: any) => (
                <option key={cat.id} value={cat.id}>{cat.icon} {cat.name}</option>
              ))}
            </select>
          </div>

          <div>
            <label className="flex items-center gap-3 cursor-pointer">
              <Controller name="is_organic" control={control} render={({ field }) => (
                <div onClick={() => field.onChange(!field.value)}
                  className={`h-5 w-9 rounded-full transition-colors relative cursor-pointer
                    ${field.value ? "bg-brand-600" : "bg-neutral-200"}`}>
                  <div className={`absolute top-0.5 h-4 w-4 rounded-full bg-white shadow transition-all
                    ${field.value ? "left-4" : "left-0.5"}`} />
                </div>
              )} />
              <span className="text-sm font-medium text-neutral-700">🌿 Certified Organic</span>
            </label>
          </div>
        </div>

        {/* Pricing */}
        <div className="card p-6 space-y-4">
          <h2 className="font-display font-semibold text-neutral-800">Pricing</h2>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-neutral-700 mb-1.5">Price (USD) *</label>
              <input
                {...register("price", { valueAsNumber: true })}
                type="number" step="0.01" min="0.01"
                className={`input ${errors.price ? "input-error" : ""}`}
                placeholder="0.00"
              />
              {errors.price && <p className="text-error text-xs mt-1">{errors.price.message}</p>}
            </div>
            <div>
              <label className="block text-sm font-medium text-neutral-700 mb-1.5">
                Compare at price <span className="text-neutral-400 font-normal">(optional)</span>
              </label>
              <input
                {...register("compare_at_price", { valueAsNumber: true, setValueAs: (v) => v === "" ? null : Number(v) })}
                type="number" step="0.01" min="0.01"
                className="input"
                placeholder="Original price"
              />
            </div>
          </div>
          <div>
            <label className="block text-sm font-medium text-neutral-700 mb-1.5">Unit *</label>
            <select {...register("unit")} className="input">
              {UNITS.map((u) => <option key={u} value={u}>{u}</option>)}
            </select>
          </div>
        </div>

        {/* Inventory */}
        <div className="card p-6 space-y-4">
          <h2 className="font-display font-semibold text-neutral-800">Inventory</h2>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-neutral-700 mb-1.5">Stock quantity *</label>
              <input {...register("stock_quantity", { valueAsNumber: true })} type="number" min="0" className={`input ${errors.stock_quantity ? "input-error" : ""}`} />
              {errors.stock_quantity && <p className="text-error text-xs mt-1">{errors.stock_quantity.message}</p>}
            </div>
            <div>
              <label className="block text-sm font-medium text-neutral-700 mb-1.5">Low stock alert</label>
              <input {...register("low_stock_threshold", { valueAsNumber: true })} type="number" min="0" className="input" placeholder="10" />
            </div>
            <div>
              <label className="block text-sm font-medium text-neutral-700 mb-1.5">Min order quantity</label>
              <input {...register("minimum_order_quantity", { valueAsNumber: true })} type="number" min="1" className="input" />
            </div>
            <div>
              <label className="block text-sm font-medium text-neutral-700 mb-1.5">Max order quantity</label>
              <input {...register("maximum_order_quantity", { valueAsNumber: true, setValueAs: (v) => v === "" ? null : Number(v) })} type="number" min="1" className="input" placeholder="No limit" />
            </div>
          </div>
        </div>

        {/* Tags */}
        <div className="card p-6 space-y-4">
          <h2 className="font-display font-semibold text-neutral-800">Tags</h2>
          <div>
            <label className="block text-sm font-medium text-neutral-700 mb-1.5">
              Add tags <span className="text-neutral-400 font-normal">— press Enter or comma to add</span>
            </label>
            <div className={`input flex flex-wrap gap-2 min-h-[42px] h-auto py-2 ${tags.length > 0 ? "pt-1.5 pb-1.5" : ""}`}>
              {tags.map((tag) => (
                <span key={tag} className="badge bg-brand-100 text-brand-700 gap-1">
                  {tag}
                  <button type="button" onClick={() => setValue("tags", tags.filter((t) => t !== tag))}>
                    <X className="h-3 w-3" />
                  </button>
                </span>
              ))}
              <input
                value={tagInput}
                onChange={(e) => setTagInput(e.target.value)}
                onKeyDown={addTag}
                placeholder={tags.length === 0 ? "e.g. organic, fresh, seasonal…" : ""}
                className="flex-1 min-w-[120px] outline-none text-sm bg-transparent"
              />
            </div>
            <p className="text-xs text-neutral-400 mt-1">{tags.length}/10 tags</p>
          </div>
        </div>

        <div className="flex gap-3">
          <button type="button" onClick={() => router.back()} className="btn-md btn-secondary flex-1">
            Cancel
          </button>
          <button type="submit" disabled={mutation.isPending} className="btn-md btn-primary flex-1">
            {mutation.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Plus className="h-4 w-4" />}
            Create Product
          </button>
        </div>
      </form>
    </div>
  );
}
