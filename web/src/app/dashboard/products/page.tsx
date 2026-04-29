"use client";

import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { motion } from "framer-motion";
import {
  Plus, Search, Package, Eye, EyeOff, Archive,
  MoreVertical, Edit, Trash2, AlertTriangle,
} from "lucide-react";
import Image from "next/image";
import Link from "next/link";
import toast from "react-hot-toast";
import { productApi } from "@/lib/api/product.api";
import type { Product } from "@/types";

const STATUS_TABS = [
  { value: "",              label: "All"          },
  { value: "ACTIVE",        label: "Active"       },
  { value: "DRAFT",         label: "Drafts"       },
  { value: "OUT_OF_STOCK",  label: "Out of Stock" },
  { value: "ARCHIVED",      label: "Archived"     },
] as const;

const STATUS_BADGE: Record<string, string> = {
  ACTIVE:       "badge-success",
  DRAFT:        "badge-neutral",
  OUT_OF_STOCK: "badge-warning",
  ARCHIVED:     "badge bg-neutral-100 text-neutral-500",
};

function ProductRow({ product, onStatusChange, onDelete }: {
  product: Product;
  onStatusChange: (id: string, status: string) => void;
  onDelete: (id: string) => void;
}) {
  const [menuOpen, setMenuOpen] = useState(false);
  const primaryImage = product.images?.find((i) => i.is_primary)?.image_url;

  return (
    <motion.tr
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      className="border-b border-neutral-100 hover:bg-neutral-50/50 transition-colors"
    >
      <td className="px-4 py-3">
        <div className="flex items-center gap-3">
          <div className="h-12 w-12 rounded-xl bg-neutral-100 overflow-hidden shrink-0">
            {primaryImage
              ? <Image src={primaryImage} alt={product.name} width={48} height={48} className="w-full h-full object-cover" />
              : <Package className="h-5 w-5 text-neutral-300 m-3.5" />}
          </div>
          <div>
            <p className="font-medium text-sm text-neutral-900 line-clamp-1">{product.name}</p>
            <p className="text-xs text-neutral-500">{product.category_name || "Uncategorized"}</p>
          </div>
        </div>
      </td>
      <td className="px-4 py-3 text-sm text-neutral-700">
        ${product.price}/{product.unit?.toLowerCase()}
      </td>
      <td className="px-4 py-3">
        <span className={`badge text-xs ${product.stock_quantity <= 10 && product.stock_quantity > 0 ? "badge-warning" : ""}`}>
          {product.stock_quantity} {product.unit}
          {product.stock_quantity <= 10 && product.stock_quantity > 0 &&
            <AlertTriangle className="h-3 w-3 ml-1" />}
        </span>
      </td>
      <td className="px-4 py-3">
        <span className={`badge text-xs ${STATUS_BADGE[product.status] || "badge-neutral"}`}>
          {product.status.replace("_", " ")}
        </span>
      </td>
      <td className="px-4 py-3 text-sm text-neutral-600">{product.order_count ?? 0} orders</td>
      <td className="px-4 py-3">
        <div className="flex items-center gap-2 justify-end">
          <Link
            href={`/dashboard/products/${product.id}`}
            className="h-8 w-8 rounded-lg hover:bg-neutral-100 flex items-center justify-center text-neutral-500 transition-colors"
          >
            <Edit className="h-4 w-4" />
          </Link>
          <div className="relative">
            <button
              onClick={() => setMenuOpen(!menuOpen)}
              className="h-8 w-8 rounded-lg hover:bg-neutral-100 flex items-center justify-center text-neutral-500 transition-colors"
            >
              <MoreVertical className="h-4 w-4" />
            </button>
            {menuOpen && (
              <div className="absolute right-0 top-full mt-1 w-44 card py-1 z-10 shadow-modal">
                {product.status === "DRAFT" && (
                  <button onClick={() => { onStatusChange(product.id, "ACTIVE"); setMenuOpen(false); }}
                    className="w-full flex items-center gap-2 px-3 py-2 text-sm text-neutral-700 hover:bg-neutral-50">
                    <Eye className="h-4 w-4 text-brand-600" /> Publish
                  </button>
                )}
                {product.status === "ACTIVE" && (
                  <button onClick={() => { onStatusChange(product.id, "DRAFT"); setMenuOpen(false); }}
                    className="w-full flex items-center gap-2 px-3 py-2 text-sm text-neutral-700 hover:bg-neutral-50">
                    <EyeOff className="h-4 w-4 text-amber-500" /> Unpublish
                  </button>
                )}
                {product.status !== "ARCHIVED" && (
                  <button onClick={() => { onStatusChange(product.id, "ARCHIVED"); setMenuOpen(false); }}
                    className="w-full flex items-center gap-2 px-3 py-2 text-sm text-neutral-700 hover:bg-neutral-50">
                    <Archive className="h-4 w-4 text-neutral-400" /> Archive
                  </button>
                )}
                <div className="my-1 border-t border-neutral-100" />
                <button onClick={() => { onDelete(product.id); setMenuOpen(false); }}
                  className="w-full flex items-center gap-2 px-3 py-2 text-sm text-error hover:bg-red-50">
                  <Trash2 className="h-4 w-4" /> Delete
                </button>
              </div>
            )}
          </div>
        </div>
      </td>
    </motion.tr>
  );
}

export default function FarmerProductsPage() {
  const queryClient = useQueryClient();
  const [statusFilter, setStatusFilter] = useState("");
  const [search, setSearch]             = useState("");

  const { data, isLoading } = useQuery({
    queryKey: ["farmer", "products", statusFilter, search],
    queryFn:  () => productApi.listMyProducts({
      status: statusFilter || undefined,
      search: search || undefined,
    }),
  });

  const products: Product[] = (data as any)?.results ?? [];

  const statusMutation = useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) =>
      productApi.setStatus(id, status),
    onSuccess: () => {
      toast.success("Product status updated.");
      queryClient.invalidateQueries({ queryKey: ["farmer", "products"] });
    },
    onError: (err: any) => toast.error(err.message || "Failed to update status."),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => productApi.deleteProduct(id),
    onSuccess: () => {
      toast.success("Product deleted.");
      queryClient.invalidateQueries({ queryKey: ["farmer", "products"] });
    },
    onError: (err: any) => toast.error(err.message || "Cannot delete product."),
  });

  return (
    <div className="container-app py-8">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-display-md text-neutral-900">Products</h1>
          <p className="text-neutral-500 text-sm mt-1">Manage your listings</p>
        </div>
        <Link href="/dashboard/products/new" className="btn-md btn-primary">
          <Plus className="h-4 w-4" /> Add Product
        </Link>
      </div>

      {/* Tabs + Search */}
      <div className="flex flex-col sm:flex-row gap-4 mb-6">
        <div className="flex gap-1 bg-neutral-100 rounded-xl p-1 overflow-x-auto">
          {STATUS_TABS.map((tab) => (
            <button
              key={tab.value}
              onClick={() => setStatusFilter(tab.value)}
              className={`px-3 py-1.5 rounded-lg text-sm font-medium whitespace-nowrap transition-all
                ${statusFilter === tab.value
                  ? "bg-white text-neutral-900 shadow-card"
                  : "text-neutral-500 hover:text-neutral-700"}`}
            >
              {tab.label}
            </button>
          ))}
        </div>
        <div className="relative flex-1 max-w-xs">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-neutral-400" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search products…"
            className="input pl-9"
          />
        </div>
      </div>

      {/* Table */}
      <div className="card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead className="border-b border-neutral-100 bg-neutral-50">
              <tr>
                {["Product", "Price", "Stock", "Status", "Sales", ""].map((h) => (
                  <th key={h} className="px-4 py-3 text-left text-xs font-semibold text-neutral-500 uppercase tracking-wide">
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {isLoading
                ? Array.from({ length: 5 }).map((_, i) => (
                    <tr key={i} className="border-b border-neutral-100">
                      {Array.from({ length: 6 }).map((_, j) => (
                        <td key={j} className="px-4 py-3">
                          <div className="skeleton h-4 rounded w-full" />
                        </td>
                      ))}
                    </tr>
                  ))
                : products.length === 0
                ? <tr>
                    <td colSpan={6} className="px-4 py-16 text-center text-neutral-400">
                      <Package className="h-10 w-10 mx-auto mb-3 text-neutral-200" />
                      <p className="font-medium">No products yet</p>
                      <p className="text-sm mt-1">
                        <Link href="/dashboard/products/new" className="text-brand-600 font-medium">Add your first product</Link>
                      </p>
                    </td>
                  </tr>
                : products.map((product) => (
                    <ProductRow
                      key={product.id}
                      product={product}
                      onStatusChange={(id, status) => statusMutation.mutate({ id, status })}
                      onDelete={(id) => {
                        if (confirm("Delete this product? This cannot be undone.")) {
                          deleteMutation.mutate(id);
                        }
                      }}
                    />
                  ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
