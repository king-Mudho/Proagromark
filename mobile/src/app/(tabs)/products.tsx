/**
 * app/(tabs)/products.tsx (Mobile — Farmer only)
 * Farmer product management: list, quick status toggle, add new.
 */

import React, { useState } from "react";
import {
  View, Text, StyleSheet, FlatList,
  TouchableOpacity, Alert, RefreshControl, ActivityIndicator,
} from "react-native";
import { router } from "expo-router";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import Toast from "react-native-toast-message";
import { productService } from "@/services/product.service";
import type { Product } from "@/types";

const BRAND_GREEN = "#16a34a";

const STATUS_COLOR: Record<string, { bg: string; text: string }> = {
  ACTIVE:       { bg: "#dcfce7", text: "#15803d" },
  DRAFT:        { bg: "#f5f5f5", text: "#737373" },
  OUT_OF_STOCK: { bg: "#fef3c7", text: "#b45309" },
  ARCHIVED:     { bg: "#fee2e2", text: "#dc2626" },
};

function ProductRow({
  product,
  onToggleStatus,
}: {
  product: Product;
  onToggleStatus: (p: Product) => void;
}) {
  const statusCfg = STATUS_COLOR[product.status] ?? STATUS_COLOR.DRAFT;

  return (
    <TouchableOpacity
      style={styles.card}
      onPress={() => router.push({ pathname: "/product/[id]", params: { id: product.id } } as any)}
      activeOpacity={0.8}
    >
      <View style={styles.cardBody}>
        <View style={styles.cardInfo}>
          <Text style={styles.productName} numberOfLines={1}>{product.name}</Text>
          <Text style={styles.productPrice}>
            ${product.price}/{product.unit?.toLowerCase()}
          </Text>
          <Text style={styles.productStock}>
            Stock: {product.stock_quantity} {product.unit?.toLowerCase()}
          </Text>
        </View>
        <View style={styles.cardActions}>
          <View style={[styles.statusBadge, { backgroundColor: statusCfg.bg }]}>
            <Text style={[styles.statusText, { color: statusCfg.text }]}>
              {product.status.replace("_", " ")}
            </Text>
          </View>
          {(product.status === "DRAFT" || product.status === "ACTIVE") && (
            <TouchableOpacity
              style={styles.toggleBtn}
              onPress={() => onToggleStatus(product)}
            >
              <Text style={styles.toggleBtnText}>
                {product.status === "ACTIVE" ? "Unpublish" : "Publish"}
              </Text>
            </TouchableOpacity>
          )}
        </View>
      </View>
    </TouchableOpacity>
  );
}

const STATUS_TABS = [
  { label: "All",       value: undefined },
  { label: "Active",    value: "ACTIVE"  },
  { label: "Draft",     value: "DRAFT"   },
  { label: "No Stock",  value: "OUT_OF_STOCK" },
];

export default function ProductsScreen() {
  const insets      = useSafeAreaInsets();
  const queryClient = useQueryClient();
  const [statusFilter, setStatusFilter] = useState<string | undefined>(undefined);

  const { data, isLoading, refetch, isRefetching } = useQuery({
    queryKey: ["farmer", "products", statusFilter],
    queryFn:  () => productService.listMyProducts({ status: statusFilter }),
  });

  const products: Product[] = (data as any)?.results ?? [];

  const statusMutation = useMutation({
    mutationFn: ({ id, newStatus }: { id: string; newStatus: string }) =>
      productService.setStatus(id, newStatus),
    onSuccess: () => {
      Toast.show({ type: "success", text1: "Product updated." });
      queryClient.invalidateQueries({ queryKey: ["farmer", "products"] });
    },
    onError: (err: any) =>
      Toast.show({ type: "error", text1: err.message || "Failed to update product." }),
  });

  function handleToggle(product: Product) {
    const newStatus = product.status === "ACTIVE" ? "DRAFT" : "ACTIVE";
    const actionLabel = product.status === "ACTIVE" ? "Unpublish" : "Publish";

    Alert.alert(
      `${actionLabel} Product`,
      `${actionLabel} "${product.name}"?`,
      [
        { text: "Cancel", style: "cancel" },
        {
          text: actionLabel,
          onPress: () => statusMutation.mutate({ id: product.id, newStatus }),
        },
      ]
    );
  }

  return (
    <View style={[styles.container, { paddingTop: insets.top }]}>
      {/* Header */}
      <View style={styles.header}>
        <Text style={styles.title}>My Products</Text>
        <TouchableOpacity
          style={styles.addBtn}
          onPress={() => router.push("/dashboard/products/new" as any)}
        >
          <Text style={styles.addBtnText}>+ Add</Text>
        </TouchableOpacity>
      </View>

      {/* Status tabs */}
      <View style={styles.tabs}>
        {STATUS_TABS.map((tab) => (
          <TouchableOpacity
            key={tab.label}
            style={[styles.tab, statusFilter === tab.value && styles.tabActive]}
            onPress={() => setStatusFilter(tab.value)}
          >
            <Text style={[styles.tabText, statusFilter === tab.value && styles.tabTextActive]}>
              {tab.label}
            </Text>
          </TouchableOpacity>
        ))}
      </View>

      <FlatList
        data={products}
        keyExtractor={(item) => item.id}
        contentContainerStyle={styles.list}
        showsVerticalScrollIndicator={false}
        refreshControl={
          <RefreshControl refreshing={isRefetching} onRefresh={refetch} tintColor={BRAND_GREEN} />
        }
        renderItem={({ item }) => (
          <ProductRow product={item} onToggleStatus={handleToggle} />
        )}
        ItemSeparatorComponent={() => <View style={{ height: 10 }} />}
        ListEmptyComponent={
          isLoading ? (
            <ActivityIndicator color={BRAND_GREEN} style={{ marginTop: 60 }} />
          ) : (
            <View style={styles.empty}>
              <Text style={styles.emptyEmoji}>📦</Text>
              <Text style={styles.emptyTitle}>No products yet</Text>
              <Text style={styles.emptyBody}>
                Tap "+ Add" to list your first product on the marketplace.
              </Text>
              <TouchableOpacity
                style={styles.emptyBtn}
                onPress={() => router.push("/dashboard/products/new" as any)}
              >
                <Text style={styles.emptyBtnText}>Add Your First Product</Text>
              </TouchableOpacity>
            </View>
          )
        }
      />
    </View>
  );
}

const styles = StyleSheet.create({
  container:        { flex: 1, backgroundColor: "#fafafa" },
  header:           {
    flexDirection: "row", alignItems: "center", justifyContent: "space-between",
    paddingHorizontal: 16, paddingTop: 8, paddingBottom: 8,
  },
  title:            { fontSize: 24, fontWeight: "700", color: "#171717" },
  addBtn:           { backgroundColor: BRAND_GREEN, paddingHorizontal: 16, paddingVertical: 8, borderRadius: 10 },
  addBtnText:       { color: "#fff", fontWeight: "700", fontSize: 14 },
  tabs:             { flexDirection: "row", paddingHorizontal: 12, paddingBottom: 10, gap: 8 },
  tab:              { paddingHorizontal: 14, paddingVertical: 7, borderRadius: 20, backgroundColor: "#f5f5f5" },
  tabActive:        { backgroundColor: BRAND_GREEN },
  tabText:          { fontSize: 12, fontWeight: "600", color: "#737373" },
  tabTextActive:    { color: "#fff" },
  list:             { paddingHorizontal: 16, paddingBottom: 100 },
  card:             {
    backgroundColor: "#fff", borderRadius: 14, padding: 14,
    shadowColor: "#000", shadowOffset: { width: 0, height: 1 },
    shadowOpacity: 0.06, elevation: 2,
  },
  cardBody:         { flexDirection: "row", justifyContent: "space-between", alignItems: "flex-start" },
  cardInfo:         { flex: 1, paddingRight: 12 },
  productName:      { fontSize: 14, fontWeight: "700", color: "#171717" },
  productPrice:     { fontSize: 13, color: BRAND_GREEN, fontWeight: "600", marginTop: 3 },
  productStock:     { fontSize: 11, color: "#a3a3a3", marginTop: 2 },
  cardActions:      { alignItems: "flex-end", gap: 8 },
  statusBadge:      { paddingHorizontal: 8, paddingVertical: 3, borderRadius: 20 },
  statusText:       { fontSize: 10, fontWeight: "600" },
  toggleBtn:        { backgroundColor: "#f0fdf4", paddingHorizontal: 10, paddingVertical: 5, borderRadius: 8 },
  toggleBtnText:    { fontSize: 11, fontWeight: "600", color: BRAND_GREEN },
  empty:            { alignItems: "center", paddingTop: 60, paddingHorizontal: 32 },
  emptyEmoji:       { fontSize: 48, marginBottom: 12 },
  emptyTitle:       { fontSize: 18, fontWeight: "700", color: "#171717", textAlign: "center" },
  emptyBody:        { fontSize: 13, color: "#737373", textAlign: "center", marginTop: 6, lineHeight: 20 },
  emptyBtn:         { marginTop: 20, backgroundColor: BRAND_GREEN, paddingHorizontal: 24, paddingVertical: 12, borderRadius: 12 },
  emptyBtnText:     { color: "#fff", fontWeight: "700", fontSize: 14 },
});
