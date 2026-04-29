"use client";

/**
 * app/dashboard/products/[id]/page.tsx
 * Edit product — details, images, inventory, status toggle.
 */

import { useState, useEffect } from "react";
import { useParams, useRouter } from "next/navigation";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import toast from "react-hot-toast";
import { ArrowLeft, Save, Trash2, Upload, Star, Package } from "lucide-react";
import Link from "next/link";
import { productApi } from "@/lib/api/product.api";
import { QK } from "@/lib/query-keys";
import type { Product, ProductStatus } from "@/types";

const STATUS_OPTIONS: { label: string; value: string; color: string }[] = [
  { label: "Active",    value: "ACTIVE",    color: "text-success" },
  { label: "Draft",     value: "DRAFT",     color: "text-neutral-500" },
  { label: "Archived",  value: "ARCHIVED",  color: "text-error" },
];

export default function ProductEditPage() {
  const { id }     = useParams<{ id: string }>();
  const router     = useRouter();
  const queryClient = useQueryClient();

  const { data, isLoading } = useQuery({
    queryKey: QK.products.mineDetail(id),
    queryFn:  () => productApi.getMyProduct(id),
  });

  const product = (data as any)?.data as Product | undefined;

  const [form, setForm] = useState({
    name:                  "",
    description:           "",
    price:                 "",
    stock_quantity:        0,
    minimum_order_quantity: 1,
    unit:                  "KG",
    is_organic:            false,
    tags:                  "",
  });

  useEffect(() => {
    if (product) {
      setForm({
        name:                   product.name,
        description:            product.description,
        price:                  product.price,
        stock_quantity:         product.stock_quantity,
        minimum_order_quantity: product.minimum_order_quantity,
        unit:                   product.unit,
        is_organic:             product.is_organic,
        tags:                   (product.tags ?? []).join(", "),
      });
    }
  }, [product]);

  const updateMutation = useMutation({
    mutationFn: (payload: Record<string, unknown>) =>
      productApi.updateProduct(id, payload),
    onSuccess: () => {
      toast.success("Product updated.");
      queryClient.invalidateQueries({ queryKey: QK.products.mine() });
      queryClient.invalidateQueries({ queryKey: QK.products.mineDetail(id) });
    },
    onError: (err: any) => toast.error(err.message || "Failed to update product."),
  });

  const statusMutation = useMutation({
    mutationFn: (status: string) => productApi.setStatus(id, status),
    onSuccess: () => {
      toast.success("Status updated.");
      queryClient.invalidateQueries({ queryKey: QK.products.mineDetail(id) });
      queryClient.invalidateQueries({ queryKey: QK.products.mine() });
    },
    onError: (err: any) => toast.error(err.message || "Failed to change status."),
  });

  const deleteMutation = useMutation({
    mutationFn: () => productApi.deleteProduct(id),
    onSuccess: () => {
      toast.success("Product deleted.");
      router.push("/dashboard/products");
    },
    onError: (err: any) => toast.error(err.message || "Failed to delete product."),
  });

  function handleSave() {
    updateMutation.mutate({
      ...form,
      price:          form.price,
      stock_quantity: Number(form.stock_quantity),
      minimum_order_quantity: Number(form.minimum_order_quantity),
      tags:           form.tags.split(",").map((t) => t.trim()).filter(Boolean),
    });
  }

  function handleDelete() {
    if (!window.confirm(`Delete "${product?.name}"? This cannot be undone.`)) return;
    deleteMutation.mutate();
  }

  function Field({ label, children }: { label: string; children: React.ReactNode }) {
    return (
      <div>
        <label className="block text-sm font-medium text-neutral-700 mb-1.5">{label}</label>
        {children}
      </div>
    );
  }

  if (isLoading) {
    return (
      <div className="container-app py-8 space-y-4">
        <div className="skeleton h-8 w-48 rounded" />
        <div className="card p-6 space-y-4">
          {Array.from({ length: 5 }).map((_, i) => <div key={i} className="skeleton h-10 w-full rounded" />)}
        </div>
      </div>
    );
  }

  if (!product) {
    return (
      <div className="container-app py-8 text-center">
        <Package className="h-10 w-10 text-neutral-300 mx-auto mb-3" />
        <p className="text-neutral-500">Product not found.</p>
        <Link href="/dashboard/products" className="btn-md btn-primary mt-4 inline-flex">Back to Products</Link>
      </div>
    );
  }

  return (
    <div className="container-app py-8 max-w-3xl">
      {/* Header */}
      <div className="flex items-center justify-between mb-6">
        <div className="flex items-center gap-3">
          <Link href="/dashboard/products" className="h-9 w-9 rounded-xl border border-neutral-200 flex items-center justify-center hover:bg-neutral-50 transition-colors">
            <ArrowLeft className="h-4 w-4 text-neutral-500" />
          </Link>
          <div>
            <h1 className="text-display-sm text-neutral-900">Edit Product</h1>
            <p className="text-sm text-neutral-500">{product.name}</p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <button onClick={handleDelete} disabled={deleteMutation.isPending}
            className="btn-md btn-danger gap-2">
            <Trash2 className="h-4 w-4" /> Delete
          </button>
          <button onClick={handleSave} disabled={updateMutation.isPending}
            className="btn-md btn-primary gap-2">
            <Save className="h-4 w-4" /> {updateMutation.isPending ? "Saving…" : "Save Changes"}
          </button>
        </div>
      </div>

      <div className="space-y-5">
        {/* Basic Details */}
        <div className="card p-6 space-y-4">
          <h2 className="font-display font-semibold text-neutral-800">Basic Details</h2>

          <Field label="Product Name">
            <input className="input" value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })} />
          </Field>

          <Field label="Description">
            <textarea className="input min-h-[100px] resize-none" value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })} />
          </Field>

          <div className="grid grid-cols-2 gap-4">
            <Field label="Price (USD)">
              <input type="number" step="0.01" min="0" className="input" value={form.price}
                onChange={(e) => setForm({ ...form, price: e.target.value })} />
            </Field>
            <Field label="Unit">
              <select className="input" value={form.unit}
                onChange={(e) => setForm({ ...form, unit: e.target.value })}>
                {["KG", "TONNE", "LITRE", "PIECE", "BUNDLE", "BAG", "BOX", "DOZEN", "CRATE"].map((u) => (
                  <option key={u} value={u}>{u}</option>
                ))}
              </select>
            </Field>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <Field label="Stock Quantity">
              <input type="number" min="0" className="input" value={form.stock_quantity}
                onChange={(e) => setForm({ ...form, stock_quantity: Number(e.target.value) })} />
            </Field>
            <Field label="Min. Order Quantity">
              <input type="number" min="1" className="input" value={form.minimum_order_quantity}
                onChange={(e) => setForm({ ...form, minimum_order_quantity: Number(e.target.value) })} />
            </Field>
          </div>

          <Field label="Tags (comma-separated)">
            <input className="input" placeholder="maize, organic, seasonal" value={form.tags}
              onChange={(e) => setForm({ ...form, tags: e.target.value })} />
          </Field>

          <label className="flex items-center gap-3 cursor-pointer">
            <input type="checkbox" checked={form.is_organic}
              onChange={(e) => setForm({ ...form, is_organic: e.target.checked })}
              className="h-4 w-4 rounded border-neutral-300 text-brand-600 focus:ring-brand-500" />
            <span className="text-sm text-neutral-700">Certified Organic Product</span>
          </label>
        </div>

        {/* Status */}
        <div className="card p-6">
          <h2 className="font-display font-semibold text-neutral-800 mb-4">Listing Status</h2>
          <div className="flex gap-2">
            {STATUS_OPTIONS.map((opt) => (
              <button
                key={opt.value}
                onClick={() => statusMutation.mutate(opt.value)}
                disabled={statusMutation.isPending || product.status === opt.value}
                className={`btn-md ${product.status === opt.value ? "btn-primary" : "btn-secondary"}`}
              >
                {opt.label}
              </button>
            ))}
          </div>
          <p className="text-xs text-neutral-400 mt-3">
            Current status: <span className="font-semibold">{product.status}</span>.
            Only Active products appear in the marketplace.
          </p>
        </div>

        {/* Images section */}
        <div className="card p-6">
          <h2 className="font-display font-semibold text-neutral-800 mb-4">
            Product Images ({product.images?.length ?? 0}/8)
          </h2>
          <div className="grid grid-cols-3 sm:grid-cols-4 gap-3">
            {(product.images ?? []).map((img) => (
              <div key={img.id} className="relative aspect-square rounded-xl overflow-hidden bg-neutral-100 group">
                <img src={img.image_url} alt="" className="h-full w-full object-cover" />
                {img.is_primary && (
                  <div className="absolute top-1.5 left-1.5">
                    <span className="badge bg-brand-600 text-white text-2xs">Primary</span>
                  </div>
                )}
              </div>
            ))}
            {(product.images?.length ?? 0) < 8 && (
              <label className="aspect-square rounded-xl border-2 border-dashed border-neutral-200 flex flex-col items-center justify-center cursor-pointer hover:border-brand-400 hover:bg-brand-50 transition-all">
                <Upload className="h-5 w-5 text-neutral-400 mb-1" />
                <span className="text-xs text-neutral-400">Add photo</span>
                <input type="file" accept="image/*" className="hidden" />
              </label>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
