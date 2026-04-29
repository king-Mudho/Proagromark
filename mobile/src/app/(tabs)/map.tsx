/**
 * app/(tabs)/map.tsx (Mobile — Driver only)
 * Active delivery map with real-time location and navigation shortcut.
 * Uses expo-location for GPS and Linking for native Maps integration.
 */

import React, { useEffect, useState } from "react";
import {
  View, Text, StyleSheet, TouchableOpacity,
  Linking, Platform, ActivityIndicator, Alert,
} from "react-native";
import * as Location from "expo-location";
import { useQuery } from "@tanstack/react-query";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { logisticsApi } from "@/services/logistics.service";

const BRAND_GREEN = "#16a34a";

export default function MapScreen() {
  const insets = useSafeAreaInsets();
  const [locationPermission, setLocationPermission] = useState<boolean | null>(null);
  const [currentLocation, setCurrentLocation] = useState<{
    latitude: number; longitude: number;
  } | null>(null);

  // Fetch active delivery (IN_TRANSIT or PICKED_UP)
  const { data, isLoading } = useQuery({
    queryKey: ["driver", "active-delivery"],
    queryFn:  () => logisticsApi.getDriverDeliveries({ status: "IN_TRANSIT" }),
    refetchInterval: 10_000,
  });

  const deliveries = (data as any)?.results ?? [];
  const activeDelivery = deliveries[0] ?? null;

  useEffect(() => {
    async function requestPermission() {
      const { status } = await Location.requestForegroundPermissionsAsync();
      setLocationPermission(status === "granted");
      if (status === "granted") {
        const loc = await Location.getCurrentPositionAsync({
          accuracy: Location.Accuracy.High,
        });
        setCurrentLocation({
          latitude: loc.coords.latitude,
          longitude: loc.coords.longitude,
        });
      }
    }
    requestPermission();
  }, []);

  function openNavigation(
    lat: number | string,
    lng: number | string,
    label: string
  ) {
    const url =
      Platform.OS === "ios"
        ? `maps://?daddr=${lat},${lng}&q=${encodeURIComponent(label)}`
        : `google.navigation:q=${lat},${lng}`;

    Linking.canOpenURL(url)
      .then((supported) => {
        if (supported) return Linking.openURL(url);
        // Fallback to Google Maps in browser
        return Linking.openURL(
          `https://maps.google.com/?daddr=${lat},${lng}`
        );
      })
      .catch(() =>
        Alert.alert("Error", "Could not open Maps application.")
      );
  }

  // ─── Permission denied ─────────────────────────────────────────────────────
  if (locationPermission === false) {
    return (
      <View style={[styles.center, { paddingTop: insets.top }]}>
        <Text style={styles.emoji}>📍</Text>
        <Text style={styles.title}>Location Access Required</Text>
        <Text style={styles.body}>
          Enable location permissions in your device settings to use the map.
        </Text>
        <TouchableOpacity
          style={styles.btn}
          onPress={() => Linking.openSettings()}
        >
          <Text style={styles.btnText}>Open Settings</Text>
        </TouchableOpacity>
      </View>
    );
  }

  // ─── Loading ───────────────────────────────────────────────────────────────
  if (locationPermission === null || isLoading) {
    return (
      <View style={[styles.center, { paddingTop: insets.top }]}>
        <ActivityIndicator color={BRAND_GREEN} size="large" />
        <Text style={styles.loadingText}>Loading map…</Text>
      </View>
    );
  }

  // ─── No active delivery ────────────────────────────────────────────────────
  if (!activeDelivery) {
    return (
      <View style={[styles.container, { paddingTop: insets.top }]}>
        <View style={styles.header}>
          <Text style={styles.headerTitle}>Delivery Map</Text>
        </View>
        <View style={styles.center}>
          <Text style={styles.emoji}>🗺️</Text>
          <Text style={styles.title}>No Active Delivery</Text>
          <Text style={styles.body}>
            The map will show your route when you have an active delivery in progress.
          </Text>
          {currentLocation && (
            <View style={styles.locationCard}>
              <Text style={styles.locationLabel}>Your current location</Text>
              <Text style={styles.locationCoords}>
                {currentLocation.latitude.toFixed(5)},{" "}
                {currentLocation.longitude.toFixed(5)}
              </Text>
            </View>
          )}
        </View>
      </View>
    );
  }

  // ─── Active delivery ───────────────────────────────────────────────────────
  const dropoffLat = (activeDelivery as any).dropoff_latitude;
  const dropoffLng = (activeDelivery as any).dropoff_longitude;
  const dropoffAddr = (activeDelivery as any).dropoff_address ?? "Customer address";
  const pickupAddr = (activeDelivery as any).pickup_address ?? "Farm location";

  return (
    <View style={[styles.container, { paddingTop: insets.top }]}>
      <View style={styles.header}>
        <Text style={styles.headerTitle}>Active Delivery</Text>
        <View style={styles.statusPill}>
          <Text style={styles.statusText}>IN TRANSIT</Text>
        </View>
      </View>

      {/* Delivery info card */}
      <View style={styles.deliveryCard}>
        <Text style={styles.orderRef}>
          Order: {(activeDelivery as any).order_reference}
        </Text>
        <Text style={styles.customerName}>
          Customer: {(activeDelivery as any).customer_name}
        </Text>

        <View style={styles.addressSection}>
          <View style={styles.addressRow}>
            <View style={[styles.dot, { backgroundColor: "#f59e0b" }]} />
            <View style={styles.addressInfo}>
              <Text style={styles.addressLabel}>Pickup</Text>
              <Text style={styles.addressText}>{pickupAddr}</Text>
            </View>
          </View>
          <View style={styles.routeLine} />
          <View style={styles.addressRow}>
            <View style={[styles.dot, { backgroundColor: BRAND_GREEN }]} />
            <View style={styles.addressInfo}>
              <Text style={styles.addressLabel}>Dropoff</Text>
              <Text style={styles.addressText}>{dropoffAddr}</Text>
            </View>
          </View>
        </View>

        {/* Navigation buttons */}
        <View style={styles.navButtons}>
          {dropoffLat && dropoffLng ? (
            <TouchableOpacity
              style={styles.navBtn}
              onPress={() => openNavigation(dropoffLat, dropoffLng, "Customer Dropoff")}
            >
              <Text style={styles.navBtnText}>🗺️  Navigate to Dropoff</Text>
            </TouchableOpacity>
          ) : (
            <View style={styles.navBtnDisabled}>
              <Text style={styles.navBtnDisabledText}>
                ⚠️ No GPS coordinates for this delivery
              </Text>
            </View>
          )}
        </View>
      </View>

      {/* Current location */}
      {currentLocation && (
        <View style={styles.locationCard}>
          <Text style={styles.locationLabel}>📍 Your location</Text>
          <Text style={styles.locationCoords}>
            {currentLocation.latitude.toFixed(5)},{" "}
            {currentLocation.longitude.toFixed(5)}
          </Text>
          <Text style={styles.locationHint}>Sharing every 10 seconds while online</Text>
        </View>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  container:          { flex: 1, backgroundColor: "#fafafa" },
  header:             {
    flexDirection: "row", alignItems: "center", justifyContent: "space-between",
    paddingHorizontal: 16, paddingTop: 8, paddingBottom: 12,
  },
  headerTitle:        { fontSize: 22, fontWeight: "700", color: "#171717" },
  statusPill:         { backgroundColor: "#dcfce7", paddingHorizontal: 10, paddingVertical: 4, borderRadius: 20 },
  statusText:         { fontSize: 11, fontWeight: "700", color: BRAND_GREEN },
  center:             { flex: 1, alignItems: "center", justifyContent: "center", padding: 32 },
  emoji:              { fontSize: 56, marginBottom: 16 },
  title:              { fontSize: 20, fontWeight: "700", color: "#171717", textAlign: "center", marginBottom: 8 },
  body:               { fontSize: 14, color: "#737373", textAlign: "center", lineHeight: 22 },
  loadingText:        { marginTop: 16, color: "#737373", fontSize: 14 },
  btn:                { marginTop: 20, backgroundColor: BRAND_GREEN, paddingHorizontal: 24, paddingVertical: 12, borderRadius: 12 },
  btnText:            { color: "#fff", fontWeight: "600", fontSize: 14 },
  deliveryCard:       {
    marginHorizontal: 16, backgroundColor: "#fff", borderRadius: 18, padding: 18,
    shadowColor: "#000", shadowOffset: { width: 0, height: 2 }, shadowOpacity: 0.08, elevation: 3,
  },
  orderRef:           { fontSize: 14, fontWeight: "700", color: "#171717", marginBottom: 2 },
  customerName:       { fontSize: 13, color: "#737373", marginBottom: 16 },
  addressSection:     { marginBottom: 16 },
  addressRow:         { flexDirection: "row", alignItems: "flex-start", gap: 12 },
  dot:                { width: 10, height: 10, borderRadius: 5, marginTop: 3, flexShrink: 0 },
  routeLine:          { width: 1, height: 16, backgroundColor: "#e5e5e5", marginLeft: 4, marginVertical: 2 },
  addressInfo:        { flex: 1 },
  addressLabel:       { fontSize: 10, fontWeight: "600", color: "#a3a3a3", textTransform: "uppercase", letterSpacing: 0.5 },
  addressText:        { fontSize: 13, color: "#171717", marginTop: 1 },
  navButtons:         { gap: 10 },
  navBtn:             { backgroundColor: BRAND_GREEN, paddingVertical: 14, borderRadius: 12, alignItems: "center" },
  navBtnText:         { color: "#fff", fontWeight: "700", fontSize: 15 },
  navBtnDisabled:     { backgroundColor: "#fef3c7", padding: 12, borderRadius: 12, alignItems: "center" },
  navBtnDisabledText: { color: "#b45309", fontSize: 13 },
  locationCard:       {
    marginHorizontal: 16, marginTop: 14, backgroundColor: "#fff", borderRadius: 14,
    padding: 14, shadowColor: "#000", shadowOffset: { width: 0, height: 1 }, shadowOpacity: 0.04, elevation: 1,
  },
  locationLabel:      { fontSize: 13, fontWeight: "600", color: "#171717" },
  locationCoords:     { fontSize: 12, color: "#737373", marginTop: 3, fontFamily: Platform.OS === "ios" ? "Menlo" : "monospace" },
  locationHint:       { fontSize: 11, color: "#a3a3a3", marginTop: 4 },
});
