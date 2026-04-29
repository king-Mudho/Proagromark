/**
 * app/(tabs)/orders.tsx (Mobile)
 * Role-aware orders screen — Customer sees their orders, Farmer sees incoming orders.
 */

import React, { useState } from "react";
import {
  View, Text, TouchableOpacity, StyleSheet,
  FlatList, RefreshControl, ActivityIndicator, Alert,
} from "react-native";
import { router } from "expo-router";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import Toast from "react-native-toast-message";
import { useAuthStore, selectUserRole } from "@/store/auth.store";
import { orderService } from "@/services/order.service";
import type { Order } from "@/types";

const BRAND_GREEN = "#16a34a";

const STATUS_COLORS: Record<string, { bg: string; text: string; label: string }> = {
  PENDING:    { bg: "#fef3c7", text: "#d97706", label: "Pending"    },
  ACCEPTED:   { bg: "#dbeafe", text: "#2563eb", label: "Accepted"   },
  PROCESSING: { bg: "#f3e8ff", text: "#9333ea", label: "Processing" },
  READY:      { bg: "#dcfce7", text: "#16a34a", label: "Ready"      },
  DISPATCHED: { bg: "#dbeafe", text: "#2563eb", label: "Dispatched" },
  DELIVERED:  { bg: "#dcfce7", text: "#15803d", label: "Delivered"  },
  REJECTED:   { bg: "#fee2e2", text: "#dc2626", label: "Rejected"   },
  CANCELLED:  { bg: "#f5f5f5", text: "#737373", label: "Cancelled"  },
};

const FARMER_NEXT_ACTIONS: Record<string, { label: string; next: string }> = {
  PENDING:    { label: "Accept",   next: "ACCEPTED"   },
  ACCEPTED:   { label: "Start",    next: "PROCESSING" },
  PROCESSING: { label: "Mark Ready", next: "READY"    },
  READY:      { label: "Dispatch", next: "DISPATCHED" },
  DISPATCHED: { label: "Deliver",  next: "DELIVERED"  },
};

// ─── Order Card ───────────────────────────────────────────────────────────────

function OrderCard({
  order, role, onStatusChange,
}: { order: Order; role: string; onStatusChange?: (o: Order) => void }) {
  const cfg = STATUS_COLORS[order.status] ?? STATUS_COLORS.PENDING;
  const nextAction = FARMER_NEXT_ACTIONS[order.status];

  return (
    <TouchableOpacity
      style={styles.card}
      onPress={() => router.push({
        pathname: "/(tabs)/order-detail",
        params: { id: order.id, role },
      } as any)}
      activeOpacity={0.85}
    >
      <View style={styles.cardHeader}>
        <View>
          <Text style={styles.refText}>{order.reference}</Text>
          <Text style={styles.dateText}>
            {new Date(order.created_at).toLocaleDateString("en-ZW", {
              day: "numeric", month: "short",
            })}
          </Text>
        </View>
        <View style={[styles.statusBadge, { backgroundColor: cfg.bg }]}>
          <Text style={[styles.statusText, { color: cfg.text }]}>{cfg.label}</Text>
        </View>
      </View>

      <View style={styles.cardBody}>
        <Text style={styles.partyName}>
          {role === "CUSTOMER" ? `🌾 ${order.farmer_name}` : `👤 ${order.customer_name}`}
        </Text>
        <Text style={styles.itemCount}>
          {order.item_count} item{order.item_count !== 1 ? "s" : ""}
        </Text>
      </View>

      <View style={styles.cardFooter}>
        <Text style={styles.totalAmount}>${Number(order.total_amount).toFixed(2)}</Text>

        {role === "FARMER" && nextAction && onStatusChange && (
          <TouchableOpacity
            style={styles.actionBtn}
            onPress={() => onStatusChange(order)}
          >
            <Text style={styles.actionBtnText}>{nextAction.label}</Text>
          </TouchableOpacity>
        )}

        {role === "CUSTOMER" && order.status === "PENDING" && (
          <Text style={styles.hint}>Awaiting farmer confirmation</Text>
        )}
      </View>
    </TouchableOpacity>
  );
}

// ─── Main Screen ──────────────────────────────────────────────────────────────

const CUSTOMER_TABS = [
  { label: "Active",    filter: undefined },
  { label: "All",       filter: undefined },
  { label: "Delivered", filter: "DELIVERED" },
];

const FARMER_TABS = [
  { label: "New",       filter: "PENDING"   },
  { label: "Active",    filter: "ACCEPTED"  },
  { label: "All",       filter: undefined   },
];

export default function OrdersScreen() {
  const insets      = useSafeAreaInsets();
  const role        = useAuthStore(selectUserRole) ?? "CUSTOMER";
  const queryClient = useQueryClient();
  const tabs        = role === "FARMER" ? FARMER_TABS : CUSTOMER_TABS;
  const [tabIdx, setTabIdx] = useState(0);

  const currentFilter = tabs[tabIdx].filter;

  const queryFn = role === "FARMER"
    ? () => orderService.getFarmerOrders({ status: currentFilter })
    : () => orderService.getMyOrders({ status: currentFilter });

  const { data, isLoading, refetch, isRefetching } = useQuery({
    queryKey: ["orders", role, currentFilter],
    queryFn,
  });

  const orders: Order[] = (data as any)?.results ?? [];

  const statusMutation = useMutation({
    mutationFn: ({ order, next }: { order: Order; next: string }) =>
      orderService.updateOrderStatus(order.id, { status: next }),
    onSuccess: () => {
      Toast.show({ type: "success", text1: "Order status updated." });
      queryClient.invalidateQueries({ queryKey: ["orders"] });
    },
    onError: (err: any) => Toast.show({ type: "error", text1: err.message || "Failed to update." }),
  });

  function handleStatusChange(order: Order) {
    const nextAction = FARMER_NEXT_ACTIONS[order.status];
    if (!nextAction) return;
    Alert.alert(
      `${nextAction.label} Order`,
      `Move order ${order.reference} to "${nextAction.label}"?`,
      [
        { text: "Cancel", style: "cancel" },
        { text: "Confirm", onPress: () => statusMutation.mutate({ order, next: nextAction.next }) },
      ]
    );
  }

  return (
    <View style={[styles.container, { paddingTop: insets.top }]}>
      {/* Header */}
      <View style={styles.header}>
        <Text style={styles.title}>
          {role === "FARMER" ? "Incoming Orders" : "My Orders"}
        </Text>
      </View>

      {/* Tabs */}
      <View style={styles.tabs}>
        {tabs.map((tab, i) => (
          <TouchableOpacity
            key={i}
            style={[styles.tab, tabIdx === i && styles.tabActive]}
            onPress={() => setTabIdx(i)}
          >
            <Text style={[styles.tabText, tabIdx === i && styles.tabTextActive]}>
              {tab.label}
            </Text>
          </TouchableOpacity>
        ))}
      </View>

      <FlatList
        data={orders}
        keyExtractor={(item) => item.id}
        contentContainerStyle={{ padding: 16, paddingBottom: 100 }}
        showsVerticalScrollIndicator={false}
        refreshControl={
          <RefreshControl refreshing={isRefetching} onRefresh={refetch} tintColor={BRAND_GREEN} />
        }
        renderItem={({ item }) => (
          <OrderCard
            order={item}
            role={role}
            onStatusChange={role === "FARMER" ? handleStatusChange : undefined}
          />
        )}
        ItemSeparatorComponent={() => <View style={{ height: 12 }} />}
        ListEmptyComponent={
          isLoading ? (
            <ActivityIndicator color={BRAND_GREEN} style={{ marginTop: 60 }} />
          ) : (
            <View style={styles.empty}>
              <Text style={styles.emptyEmoji}>📦</Text>
              <Text style={styles.emptyTitle}>No orders here</Text>
              <Text style={styles.emptySubtitle}>
                {role === "FARMER" ? "Orders will appear when customers buy from you" : "Browse products and place your first order"}
              </Text>
            </View>
          )
        }
      />
    </View>
  );
}

// ─── Styles ───────────────────────────────────────────────────────────────────

const styles = StyleSheet.create({
  container:     { flex: 1, backgroundColor: "#fafafa" },
  header:        { paddingHorizontal: 16, paddingTop: 8, paddingBottom: 4 },
  title:         { fontSize: 24, fontWeight: "700", color: "#171717" },
  tabs:          { flexDirection: "row", paddingHorizontal: 16, paddingVertical: 12, gap: 8 },
  tab:           { paddingHorizontal: 16, paddingVertical: 8, borderRadius: 20, backgroundColor: "#f5f5f5" },
  tabActive:     { backgroundColor: BRAND_GREEN },
  tabText:       { fontSize: 13, fontWeight: "600", color: "#737373" },
  tabTextActive: { color: "#fff" },
  card: {
    backgroundColor: "#fff", borderRadius: 16, padding: 16,
    shadowColor: "#000", shadowOffset: { width: 0, height: 1 },
    shadowOpacity: 0.06, elevation: 2,
  },
  cardHeader:   { flexDirection: "row", justifyContent: "space-between", alignItems: "flex-start", marginBottom: 10 },
  refText:      { fontSize: 14, fontWeight: "700", color: "#171717" },
  dateText:     { fontSize: 12, color: "#737373", marginTop: 2 },
  statusBadge:  { paddingHorizontal: 10, paddingVertical: 4, borderRadius: 20 },
  statusText:   { fontSize: 12, fontWeight: "600" },
  cardBody:     { flexDirection: "row", justifyContent: "space-between", marginBottom: 12 },
  partyName:    { fontSize: 13, color: "#525252" },
  itemCount:    { fontSize: 12, color: "#a3a3a3" },
  cardFooter:   { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  totalAmount:  { fontSize: 16, fontWeight: "700", color: "#171717" },
  actionBtn:    { backgroundColor: BRAND_GREEN, paddingHorizontal: 16, paddingVertical: 8, borderRadius: 10 },
  actionBtnText: { color: "#fff", fontSize: 13, fontWeight: "600" },
  hint:         { fontSize: 11, color: "#a3a3a3" },
  empty:        { alignItems: "center", paddingTop: 60 },
  emptyEmoji:   { fontSize: 48, marginBottom: 12 },
  emptyTitle:   { fontSize: 18, fontWeight: "700", color: "#171717" },
  emptySubtitle: { fontSize: 13, color: "#737373", textAlign: "center", marginTop: 6, paddingHorizontal: 32 },
});
