/**
 * app/(tabs)/dashboard.tsx (Mobile - Farmer)
 */

import React from "react";
import {
  View, Text, ScrollView, StyleSheet,
  TouchableOpacity, RefreshControl, Platform,
} from "react-native";
import { router } from "expo-router";
import { useQuery } from "@tanstack/react-query";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { farmerService } from "@/services/farmer.service";
import { useAuthStore } from "@/store/auth.store";

const BRAND_GREEN = "#16a34a";
const BRAND_DARK  = "#15803d";

// ─── KYC Banner ──────────────────────────────────────────────────────────────

function KYCBanner({ status, reason }: { status: string; reason?: string }) {
  if (status === "APPROVED") return null;

  const config: Record<string, { emoji: string; title: string; body: string; bg: string; canSubmit: boolean }> = {
    PENDING: {
      emoji: "⏳",
      title: "KYC Under Review",
      body:  "Your documents are being reviewed. You'll be notified once approved.",
      bg:    "#fef3c7",
      canSubmit: false,
    },
    REJECTED: {
      emoji: "❌",
      title: "KYC Rejected",
      body:  reason || "Documents not accepted. Please resubmit.",
      bg:    "#fee2e2",
      canSubmit: true,
    },
  };

  const cfg = config[status] ?? {
    emoji: "📋",
    title: "Complete KYC",
    body:  "Submit your ID documents to start selling.",
    bg:    "#dbeafe",
    canSubmit: true,
  };

  return (
    <View style={[styles.kyc, { backgroundColor: cfg.bg }]}>
      <Text style={styles.kycEmoji}>{cfg.emoji}</Text>
      <View style={styles.kycText}>
        <Text style={styles.kycTitle}>{cfg.title}</Text>
        <Text style={styles.kycBody}>{cfg.body}</Text>
      </View>
      {cfg.canSubmit && (
        <TouchableOpacity onPress={() => router.push("/(tabs)/kyc" as any)}>
          <Text style={styles.kycLink}>Submit →</Text>
        </TouchableOpacity>
      )}
    </View>
  );
}

// ─── Stat Card ────────────────────────────────────────────────────────────────

function StatCard({
  label, value, emoji, bg,
}: { label: string; value: string | number; emoji: string; bg: string }) {
  return (
    <View style={[styles.statCard, { backgroundColor: bg }]}>
      <Text style={styles.statEmoji}>{emoji}</Text>
      <Text style={styles.statValue}>{value}</Text>
      <Text style={styles.statLabel}>{label}</Text>
    </View>
  );
}

// ─── Skeleton ─────────────────────────────────────────────────────────────────

function SkeletonCard() {
  return <View style={[styles.statCard, { backgroundColor: "#f5f5f5" }]} />;
}

// ─── Main Screen ──────────────────────────────────────────────────────────────

export default function FarmerDashboardScreen() {
  const insets = useSafeAreaInsets();
  const user   = useAuthStore((s) => s.user);

  const { data, isLoading, refetch, isRefetching } = useQuery({
    queryKey: ["farmer", "dashboard"],
    queryFn:  () => farmerService.getDashboard(),
  });

  const stats = (data as any)?.data;

  return (
    <ScrollView
      style={styles.container}
      contentContainerStyle={{ paddingTop: insets.top + 16, paddingBottom: 32 }}
      showsVerticalScrollIndicator={false}
      refreshControl={
        <RefreshControl refreshing={isRefetching} onRefresh={refetch} tintColor={BRAND_GREEN} />
      }
    >
      {/* Header */}
      <View style={styles.header}>
        <View>
          <Text style={styles.greeting}>Good morning,</Text>
          <Text style={styles.name}>{user?.first_name} 🌿</Text>
        </View>
        <TouchableOpacity
          style={styles.notifBtn}
          onPress={() => router.push("/(tabs)/notifications" as any)}
        >
          <Text style={styles.notifIcon}>🔔</Text>
        </TouchableOpacity>
      </View>

      {/* KYC Banner */}
      {stats && <KYCBanner status={stats.kyc_status} />}

      {/* Stats grid */}
      <Text style={styles.sectionTitle}>Overview</Text>
      <View style={styles.statsGrid}>
        {isLoading ? (
          Array.from({ length: 8 }).map((_, i) => <SkeletonCard key={i} />)
        ) : stats ? (
          <>
            <StatCard label="Active Products"   value={stats.active_products}                             emoji="🌾" bg="#f0fdf4" />
            <StatCard label="Pending Orders"    value={stats.pending_orders}                              emoji="📦" bg="#fefce8" />
            <StatCard label="Total Revenue"     value={`$${Number(stats.total_revenue).toLocaleString()}`} emoji="💰" bg="#ecfdf5" />
            <StatCard label="Pending Payout"    value={`$${Number(stats.pending_payout).toLocaleString()}`} emoji="🏦" bg="#eff6ff" />
            <StatCard label="Total Orders"      value={stats.total_orders}                                emoji="🛒" bg="#f0fdf4" />
            <StatCard label="This Month"        value={stats.orders_last_30_days}                         emoji="📈" bg="#fefce8" />
            <StatCard label="Rating"            value={`${Number(stats.rating).toFixed(1)} ★`}            emoji="⭐" bg="#fffbeb" />
            <StatCard label="Reviews"           value={stats.rating_count}                                emoji="💬" bg="#ecfdf5" />
          </>
        ) : null}
      </View>

      {/* Quick Actions */}
      <Text style={styles.sectionTitle}>Quick Actions</Text>
      <View style={styles.actionsGrid}>
        {[
          { label: "Add Product",    emoji: "➕", route: "/(tabs)/products/new" },
          { label: "View Orders",    emoji: "📋", route: "/(tabs)/orders" },
          { label: "My Earnings",    emoji: "💸", route: "/(tabs)/payouts" },
          { label: "Farm Profile",   emoji: "🏡", route: "/(tabs)/profile" },
        ].map((action) => (
          <TouchableOpacity
            key={action.route}
            style={styles.actionCard}
            onPress={() => router.push(action.route as any)}
          >
            <Text style={styles.actionEmoji}>{action.emoji}</Text>
            <Text style={styles.actionLabel}>{action.label}</Text>
          </TouchableOpacity>
        ))}
      </View>
    </ScrollView>
  );
}

// ─── Styles ───────────────────────────────────────────────────────────────────

const styles = StyleSheet.create({
  container:    { flex: 1, backgroundColor: "#fafafa", paddingHorizontal: 16 },
  header:       { flexDirection: "row", justifyContent: "space-between", alignItems: "center", marginBottom: 20 },
  greeting:     { fontSize: 14, color: "#737373" },
  name:         { fontSize: 24, fontWeight: "700", color: "#171717", marginTop: 2 },
  notifBtn:     { width: 40, height: 40, borderRadius: 12, backgroundColor: "#fff", alignItems: "center", justifyContent: "center", shadowColor: "#000", shadowOffset: { width: 0, height: 1 }, shadowOpacity: 0.06, elevation: 2 },
  notifIcon:    { fontSize: 18 },

  kyc:          { flexDirection: "row", alignItems: "center", borderRadius: 14, padding: 14, marginBottom: 20, gap: 10 },
  kycEmoji:     { fontSize: 20 },
  kycText:      { flex: 1 },
  kycTitle:     { fontSize: 13, fontWeight: "700", color: "#171717" },
  kycBody:      { fontSize: 12, color: "#525252", marginTop: 2 },
  kycLink:      { fontSize: 13, fontWeight: "600", color: BRAND_GREEN },

  sectionTitle: { fontSize: 16, fontWeight: "700", color: "#171717", marginBottom: 12, marginTop: 4 },

  statsGrid:    { flexDirection: "row", flexWrap: "wrap", gap: 10, marginBottom: 24 },
  statCard:     { width: "47%", borderRadius: 14, padding: 14, minHeight: 90 },
  statEmoji:    { fontSize: 22, marginBottom: 8 },
  statValue:    { fontSize: 20, fontWeight: "700", color: "#171717" },
  statLabel:    { fontSize: 11, color: "#737373", marginTop: 2 },

  actionsGrid:  { flexDirection: "row", flexWrap: "wrap", gap: 10 },
  actionCard:   { width: "47%", backgroundColor: "#fff", borderRadius: 14, padding: 16, alignItems: "center", shadowColor: "#000", shadowOffset: { width: 0, height: 1 }, shadowOpacity: 0.05, elevation: 2 },
  actionEmoji:  { fontSize: 28, marginBottom: 8 },
  actionLabel:  { fontSize: 13, fontWeight: "600", color: "#171717", textAlign: "center" },
});
