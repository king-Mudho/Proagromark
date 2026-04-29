/**
 * app/(tabs)/deliveries.tsx (Mobile - Driver)
 * Driver's delivery management screen with real-time location sharing,
 * status updates, and Google Maps navigation integration.
 */

import React, { useState, useEffect, useRef } from "react";
import {
  View, Text, TouchableOpacity, StyleSheet,
  FlatList, Alert, Linking, RefreshControl,
  Switch, ActivityIndicator, Platform,
} from "react-native";
import * as Location from "expo-location";
import { router } from "expo-router";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import Toast from "react-native-toast-message";
import { useAuthStore } from "@/store/auth.store";
import { logisticsApi } from "@/services/logistics.service";
import type { Delivery } from "@/types";

const BRAND_GREEN = "#16a34a";

const STATUS_NEXT: Record<string, { label: string; next: string } | null> = {
  ASSIGNED:   { label: "Accept",       next: "ACCEPTED"   },
  ACCEPTED:   { label: "Picked Up",    next: "PICKED_UP"  },
  PICKED_UP:  { label: "In Transit",   next: "IN_TRANSIT" },
  IN_TRANSIT: { label: "Mark Delivered", next: "DELIVERED" },
  DELIVERED:  null,
  FAILED:     null,
};

const STATUS_COLOR: Record<string, string> = {
  ASSIGNED:   "#2563eb",
  ACCEPTED:   "#9333ea",
  PICKED_UP:  "#ea580c",
  IN_TRANSIT: "#16a34a",
  DELIVERED:  "#15803d",
  FAILED:     "#dc2626",
};

// ─── Location sharing ──────────────────────────────────────────────────────────

function useLocationSharing(isOnline: boolean, activeDeliveryId?: string) {
  const intervalRef = useRef<ReturnType<typeof setInterval>>();

  useEffect(() => {
    if (!isOnline) {
      if (intervalRef.current) clearInterval(intervalRef.current);
      return;
    }

    async function shareLocation() {
      const { status } = await Location.requestForegroundPermissionsAsync();
      if (status !== "granted") return;

      const loc = await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.High });
      try {
        await logisticsApi.updateLocation({
          latitude:    loc.coords.latitude,
          longitude:   loc.coords.longitude,
          accuracy:    loc.coords.accuracy ?? undefined,
          speed_kmh:   loc.coords.speed != null ? loc.coords.speed * 3.6 : undefined,
          delivery_id: activeDeliveryId,
        });
      } catch (e) {
        // Silent — location sync is best-effort
      }
    }

    shareLocation();
    intervalRef.current = setInterval(shareLocation, 10_000); // every 10s

    return () => {
      if (intervalRef.current) clearInterval(intervalRef.current);
    };
  }, [isOnline, activeDeliveryId]);
}

// ─── Delivery Card ──────────────────────────────────────────────────────────────

function DeliveryCard({
  delivery, onStatusChange,
}: { delivery: Delivery; onStatusChange: (d: Delivery) => void }) {
  const statusColor = STATUS_COLOR[delivery.status] ?? "#737373";
  const nextAction  = STATUS_NEXT[delivery.status];

  function openNavigation() {
    const lat = (delivery as any).dropoff_latitude;
    const lng = (delivery as any).dropoff_longitude;
    if (!lat || !lng) {
      Toast.show({ type: "info", text1: "No GPS coordinates for this address." });
      return;
    }
    const url = Platform.OS === "ios"
      ? `maps://?daddr=${lat},${lng}`
      : `google.navigation:q=${lat},${lng}`;
    Linking.openURL(url).catch(() =>
      Linking.openURL(`https://maps.google.com/?daddr=${lat},${lng}`)
    );
  }

  return (
    <View style={styles.card}>
      {/* Header */}
      <View style={styles.cardHeader}>
        <View>
          <Text style={styles.orderRef}>{(delivery as any).order_reference}</Text>
          <Text style={styles.customerName}>{(delivery as any).customer_name}</Text>
        </View>
        <View style={[styles.statusBadge, { backgroundColor: `${statusColor}18` }]}>
          <Text style={[styles.statusText, { color: statusColor }]}>
            {delivery.status.replace("_", " ")}
          </Text>
        </View>
      </View>

      {/* Address */}
      <View style={styles.addressRow}>
        <View style={styles.addressDot} />
        <View style={styles.addressLine} />
        <View style={[styles.addressDot, { backgroundColor: BRAND_GREEN }]} />
      </View>
      <View style={styles.addresses}>
        <Text style={styles.addressLabel}>Pickup</Text>
        <Text style={styles.addressText} numberOfLines={1}>
          {(delivery as any).pickup_address || "Farm location"}
        </Text>
        <Text style={[styles.addressLabel, { marginTop: 8 }]}>Dropoff</Text>
        <Text style={styles.addressText} numberOfLines={1}>
          {(delivery as any).dropoff_address || "Customer address"}
        </Text>
      </View>

      {/* Fee */}
      <View style={styles.feeRow}>
        <Text style={styles.feeLabel}>Your earning</Text>
        <Text style={styles.feeAmount}>
          ${Number((delivery as any).driver_fee ?? 0).toFixed(2)}
        </Text>
      </View>

      {/* Actions */}
      <View style={styles.actions}>
        <TouchableOpacity style={styles.navBtn} onPress={openNavigation}>
          <Text style={styles.navBtnText}>🗺 Navigate</Text>
        </TouchableOpacity>

        {nextAction && (
          <TouchableOpacity
            style={styles.actionBtn}
            onPress={() => onStatusChange(delivery)}
          >
            <Text style={styles.actionBtnText}>{nextAction.label}</Text>
          </TouchableOpacity>
        )}
      </View>
    </View>
  );
}

// ─── Main Screen ────────────────────────────────────────────────────────────────

export default function DeliveriesScreen() {
  const insets      = useSafeAreaInsets();
  const queryClient = useQueryClient();
  const user        = useAuthStore((s) => s.user);
  const [isOnline, setIsOnline] = useState(false);
  const [activeDelivery, setActiveDelivery] = useState<string | undefined>();

  // Location sharing while online
  useLocationSharing(isOnline, activeDelivery);

  const { data, isLoading, refetch, isRefetching } = useQuery({
    queryKey: ["driver", "deliveries"],
    queryFn:  () => logisticsApi.getDriverDeliveries(),
    enabled:  isOnline,
    refetchInterval: isOnline ? 15_000 : false,
  });

  const deliveries: Delivery[] = (data as any)?.results ?? [];
  const inTransit = deliveries.find((d) => d.status === "IN_TRANSIT");
  useEffect(() => {
    if (inTransit) setActiveDelivery(inTransit.id);
  }, [inTransit?.id]);

  const toggleMutation = useMutation({
    mutationFn: (online: boolean) => logisticsApi.setAvailability(online, online),
    onSuccess: (_, online) => {
      setIsOnline(online);
      Toast.show({ type: "success", text1: online ? "You are now online!" : "You are offline." });
    },
    onError: () => Toast.show({ type: "error", text1: "Failed to update availability." }),
  });

  const statusMutation = useMutation({
    mutationFn: ({ deliveryId, status, note }: { deliveryId: string; status: string; note?: string }) =>
      logisticsApi.updateDeliveryStatus(deliveryId, { status, note }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["driver", "deliveries"] });
      Toast.show({ type: "success", text1: "Status updated." });
    },
    onError: (err: any) => Toast.show({ type: "error", text1: err.message || "Failed to update." }),
  });

  function handleStatusChange(delivery: Delivery) {
    const next = STATUS_NEXT[delivery.status];
    if (!next) return;

    if (next.next === "DELIVERED") {
      Alert.alert(
        "Confirm Delivery",
        `Mark order ${(delivery as any).order_reference} as delivered?`,
        [
          { text: "Cancel", style: "cancel" },
          { text: "Delivered ✓", onPress: () => statusMutation.mutate({ deliveryId: delivery.id, status: next.next }) },
        ]
      );
    } else {
      statusMutation.mutate({ deliveryId: delivery.id, status: next.next });
    }
  }

  return (
    <View style={[styles.container, { paddingTop: insets.top }]}>
      {/* Header */}
      <View style={styles.header}>
        <View>
          <Text style={styles.greeting}>Hello, {user?.first_name}</Text>
          <Text style={styles.subtitle}>
            {isOnline ? "🟢 You're online" : "⚫ You're offline"}
          </Text>
        </View>

        {/* Online toggle */}
        <View style={styles.toggleRow}>
          <Text style={styles.toggleLabel}>{isOnline ? "Online" : "Offline"}</Text>
          <Switch
            value={isOnline}
            onValueChange={(val) => toggleMutation.mutate(val)}
            trackColor={{ false: "#e5e5e5", true: BRAND_GREEN }}
            thumbColor="#fff"
            disabled={toggleMutation.isPending}
          />
        </View>
      </View>

      {/* Offline state */}
      {!isOnline && (
        <View style={styles.offlineCard}>
          <Text style={styles.offlineEmoji}>🚚</Text>
          <Text style={styles.offlineTitle}>Go online to see deliveries</Text>
          <Text style={styles.offlineBody}>
            Toggle the switch above to start accepting delivery assignments.
          </Text>
        </View>
      )}

      {/* Deliveries list */}
      {isOnline && (
        <FlatList
          data={deliveries}
          keyExtractor={(item) => item.id}
          contentContainerStyle={{ padding: 16, paddingBottom: 100 }}
          showsVerticalScrollIndicator={false}
          refreshControl={
            <RefreshControl refreshing={isRefetching} onRefresh={refetch} tintColor={BRAND_GREEN} />
          }
          renderItem={({ item }) => (
            <DeliveryCard
              delivery={item}
              onStatusChange={handleStatusChange}
            />
          )}
          ItemSeparatorComponent={() => <View style={{ height: 14 }} />}
          ListEmptyComponent={
            isLoading ? (
              <ActivityIndicator color={BRAND_GREEN} style={{ marginTop: 60 }} />
            ) : (
              <View style={styles.empty}>
                <Text style={styles.emptyEmoji}>📭</Text>
                <Text style={styles.emptyTitle}>No deliveries assigned</Text>
                <Text style={styles.emptySubtitle}>
                  Deliveries will appear here when admin assigns them to you.
                </Text>
              </View>
            )
          }
        />
      )}
    </View>
  );
}

// ─── Styles ─────────────────────────────────────────────────────────────────

const styles = StyleSheet.create({
  container:     { flex: 1, backgroundColor: "#fafafa" },
  header:        { flexDirection: "row", justifyContent: "space-between", alignItems: "center", paddingHorizontal: 16, paddingTop: 8, paddingBottom: 12 },
  greeting:      { fontSize: 20, fontWeight: "700", color: "#171717" },
  subtitle:      { fontSize: 13, color: "#737373", marginTop: 2 },
  toggleRow:     { flexDirection: "row", alignItems: "center", gap: 8 },
  toggleLabel:   { fontSize: 13, fontWeight: "600", color: "#525252" },
  offlineCard:   { flex: 1, alignItems: "center", justifyContent: "center", paddingHorizontal: 40 },
  offlineEmoji:  { fontSize: 56, marginBottom: 16 },
  offlineTitle:  { fontSize: 20, fontWeight: "700", color: "#171717", textAlign: "center", marginBottom: 8 },
  offlineBody:   { fontSize: 14, color: "#737373", textAlign: "center", lineHeight: 22 },
  card: {
    backgroundColor: "#fff", borderRadius: 18, padding: 16,
    shadowColor: "#000", shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.07, elevation: 3,
  },
  cardHeader:   { flexDirection: "row", justifyContent: "space-between", alignItems: "flex-start", marginBottom: 16 },
  orderRef:     { fontSize: 15, fontWeight: "700", color: "#171717" },
  customerName: { fontSize: 13, color: "#737373", marginTop: 2 },
  statusBadge:  { paddingHorizontal: 10, paddingVertical: 4, borderRadius: 20 },
  statusText:   { fontSize: 12, fontWeight: "600" },
  addressRow:   { flexDirection: "row", alignItems: "center", marginBottom: 8, paddingLeft: 6 },
  addressDot:   { width: 8, height: 8, borderRadius: 4, backgroundColor: "#d4d4d4" },
  addressLine:  { flex: 1, height: 1, backgroundColor: "#e5e5e5", marginHorizontal: 4 },
  addresses:    { paddingLeft: 4, marginBottom: 14 },
  addressLabel: { fontSize: 10, fontWeight: "600", color: "#a3a3a3", textTransform: "uppercase", letterSpacing: 0.5 },
  addressText:  { fontSize: 13, color: "#171717", marginTop: 2 },
  feeRow:       { flexDirection: "row", justifyContent: "space-between", paddingTop: 12, borderTopWidth: 1, borderTopColor: "#f5f5f5", marginBottom: 14 },
  feeLabel:     { fontSize: 13, color: "#737373" },
  feeAmount:    { fontSize: 16, fontWeight: "700", color: BRAND_GREEN },
  actions:      { flexDirection: "row", gap: 10 },
  navBtn: {
    flex: 1, paddingVertical: 11, borderRadius: 12,
    borderWidth: 1.5, borderColor: "#e5e5e5", alignItems: "center",
  },
  navBtnText:   { fontSize: 14, fontWeight: "600", color: "#525252" },
  actionBtn:    { flex: 1, paddingVertical: 11, borderRadius: 12, backgroundColor: BRAND_GREEN, alignItems: "center" },
  actionBtnText: { fontSize: 14, fontWeight: "700", color: "#fff" },
  empty:        { alignItems: "center", paddingTop: 60 },
  emptyEmoji:   { fontSize: 48, marginBottom: 12 },
  emptyTitle:   { fontSize: 18, fontWeight: "700", color: "#171717" },
  emptySubtitle: { fontSize: 13, color: "#737373", textAlign: "center", marginTop: 6, paddingHorizontal: 24 },
});
