/**
 * app/(tabs)/earnings.tsx (Mobile — Driver only)
 * Driver earnings summary + history list.
 */

import React from "react";
import {
  View, Text, StyleSheet, FlatList,
  RefreshControl, ActivityIndicator,
} from "react-native";
import { useQuery } from "@tanstack/react-query";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { logisticsApi } from "@/services/logistics.service";

const BRAND_GREEN = "#16a34a";

function EarningRow({ item }: { item: any }) {
  return (
    <View style={styles.row}>
      <View style={styles.rowLeft}>
        <Text style={styles.rowRef}>{item.delivery_reference}</Text>
        <Text style={styles.rowDate}>
          {new Date(item.created_at).toLocaleDateString("en-ZW", {
            day: "numeric", month: "short", year: "numeric",
          })}
        </Text>
      </View>
      <View style={styles.rowRight}>
        <Text style={styles.rowAmount}>${Number(item.net_earning).toFixed(2)}</Text>
        <View style={[styles.badge, item.paid_out ? styles.badgePaid : styles.badgePending]}>
          <Text style={[styles.badgeText, item.paid_out ? styles.badgeTextPaid : styles.badgeTextPending]}>
            {item.paid_out ? "Paid" : "Pending"}
          </Text>
        </View>
      </View>
    </View>
  );
}

export default function EarningsScreen() {
  const insets = useSafeAreaInsets();

  const { data: summaryData, isLoading: summaryLoading } = useQuery({
    queryKey: ["driver", "earnings", "summary"],
    queryFn:  () => logisticsApi.getEarningsSummary(),
  });

  const { data: earningsData, isLoading, refetch, isRefetching } = useQuery({
    queryKey: ["driver", "earnings"],
    queryFn:  () => logisticsApi.getEarnings(),
  });

  const summary = (summaryData as any)?.data ?? {};
  const earnings: any[] = (earningsData as any)?.results ?? [];

  return (
    <View style={[styles.container, { paddingTop: insets.top }]}>
      {/* Header */}
      <View style={styles.header}>
        <Text style={styles.title}>Earnings</Text>
      </View>

      {/* Summary cards */}
      <View style={styles.summaryGrid}>
        <View style={styles.summaryCard}>
          <Text style={styles.summaryLabel}>This Month</Text>
          <Text style={styles.summaryAmount}>
            ${Number(summary.this_month_earnings ?? 0).toFixed(2)}
          </Text>
          <Text style={styles.summarySub}>{summary.this_month_deliveries ?? 0} deliveries</Text>
        </View>
        <View style={styles.summaryCard}>
          <Text style={styles.summaryLabel}>Pending Payout</Text>
          <Text style={[styles.summaryAmount, { color: "#f59e0b" }]}>
            ${Number(summary.pending_payout ?? 0).toFixed(2)}
          </Text>
          <Text style={styles.summarySub}>Awaiting transfer</Text>
        </View>
        <View style={[styles.summaryCard, styles.summaryCardFull]}>
          <Text style={styles.summaryLabel}>All-Time Earnings</Text>
          <Text style={[styles.summaryAmount, { fontSize: 26 }]}>
            ${Number(summary.total_earnings ?? 0).toFixed(2)}
          </Text>
          <Text style={styles.summarySub}>
            {summary.total_deliveries ?? 0} total deliveries ·{" "}
            ⭐ {Number(summary.rating ?? 0).toFixed(1)} ({summary.rating_count ?? 0} ratings)
          </Text>
        </View>
      </View>

      {/* History */}
      <Text style={styles.sectionTitle}>Payment History</Text>

      <FlatList
        data={earnings}
        keyExtractor={(item) => item.id}
        contentContainerStyle={styles.list}
        showsVerticalScrollIndicator={false}
        refreshControl={
          <RefreshControl refreshing={isRefetching} onRefresh={refetch} tintColor={BRAND_GREEN} />
        }
        renderItem={({ item }) => <EarningRow item={item} />}
        ItemSeparatorComponent={() => <View style={styles.separator} />}
        ListEmptyComponent={
          isLoading ? (
            <ActivityIndicator color={BRAND_GREEN} style={{ marginTop: 40 }} />
          ) : (
            <View style={styles.empty}>
              <Text style={styles.emptyEmoji}>💰</Text>
              <Text style={styles.emptyTitle}>No earnings yet</Text>
              <Text style={styles.emptyBody}>
                Complete your first delivery to start earning.
              </Text>
            </View>
          )
        }
      />
    </View>
  );
}

const styles = StyleSheet.create({
  container:        { flex: 1, backgroundColor: "#fafafa" },
  header:           { paddingHorizontal: 16, paddingTop: 8, paddingBottom: 8 },
  title:            { fontSize: 24, fontWeight: "700", color: "#171717" },
  summaryGrid:      { flexDirection: "row", flexWrap: "wrap", padding: 12, gap: 10 },
  summaryCard:      {
    flex: 1, minWidth: "45%", backgroundColor: "#fff", borderRadius: 16,
    padding: 16, shadowColor: "#000", shadowOffset: { width: 0, height: 1 },
    shadowOpacity: 0.06, elevation: 2,
  },
  summaryCardFull:  { minWidth: "100%", flexBasis: "100%" },
  summaryLabel:     { fontSize: 12, color: "#737373", fontWeight: "500", marginBottom: 6 },
  summaryAmount:    { fontSize: 22, fontWeight: "700", color: BRAND_GREEN },
  summarySub:       { fontSize: 11, color: "#a3a3a3", marginTop: 4 },
  sectionTitle:     { fontSize: 16, fontWeight: "700", color: "#171717", paddingHorizontal: 16, marginBottom: 8 },
  list:             { paddingHorizontal: 16, paddingBottom: 100 },
  row:              {
    flexDirection: "row", justifyContent: "space-between", alignItems: "center",
    backgroundColor: "#fff", borderRadius: 12, padding: 14,
    shadowColor: "#000", shadowOffset: { width: 0, height: 1 }, shadowOpacity: 0.04, elevation: 1,
  },
  rowLeft:          { flex: 1 },
  rowRef:           { fontSize: 13, fontWeight: "600", color: "#171717" },
  rowDate:          { fontSize: 11, color: "#a3a3a3", marginTop: 3 },
  rowRight:         { alignItems: "flex-end", gap: 6 },
  rowAmount:        { fontSize: 15, fontWeight: "700", color: BRAND_GREEN },
  badge:            { paddingHorizontal: 8, paddingVertical: 3, borderRadius: 20 },
  badgePaid:        { backgroundColor: "#dcfce7" },
  badgePending:     { backgroundColor: "#fef3c7" },
  badgeText:        { fontSize: 10, fontWeight: "600" },
  badgeTextPaid:    { color: "#15803d" },
  badgeTextPending: { color: "#b45309" },
  separator:        { height: 8 },
  empty:            { alignItems: "center", paddingTop: 60 },
  emptyEmoji:       { fontSize: 48, marginBottom: 12 },
  emptyTitle:       { fontSize: 18, fontWeight: "700", color: "#171717" },
  emptyBody:        { fontSize: 13, color: "#737373", textAlign: "center", marginTop: 6, paddingHorizontal: 32 },
});
