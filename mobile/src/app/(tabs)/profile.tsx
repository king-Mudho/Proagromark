/**
 * app/(tabs)/profile.tsx (Mobile — All roles)
 * Account settings, personal info, security, sign out.
 * Role-aware sections: farmers see KYC status, drivers see vehicle info.
 */

import React, { useState } from "react";
import {
  View, Text, StyleSheet, ScrollView,
  TouchableOpacity, Alert, Switch, Platform,
} from "react-native";
import { router } from "expo-router";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import Toast from "react-native-toast-message";
import { useAuthStore, selectUser, selectUserRole } from "@/store/auth.store";
import { authService } from "@/services/auth.service";

const BRAND_GREEN = "#16a34a";

// ─── Row component ─────────────────────────────────────────────────────────────

function ProfileRow({
  label, value, onPress, destructive = false,
}: {
  label: string;
  value?: string;
  onPress?: () => void;
  destructive?: boolean;
}) {
  return (
    <TouchableOpacity
      style={styles.row}
      onPress={onPress}
      disabled={!onPress}
      activeOpacity={onPress ? 0.7 : 1}
    >
      <Text style={[styles.rowLabel, destructive && styles.rowLabelDestructive]}>
        {label}
      </Text>
      {value ? (
        <Text style={styles.rowValue} numberOfLines={1}>{value}</Text>
      ) : onPress ? (
        <Text style={styles.rowChevron}>›</Text>
      ) : null}
    </TouchableOpacity>
  );
}

function SectionHeader({ title }: { title: string }) {
  return <Text style={styles.sectionHeader}>{title}</Text>;
}

// ─── Main Screen ───────────────────────────────────────────────────────────────

export default function ProfileScreen() {
  const insets      = useSafeAreaInsets();
  const user        = useAuthStore(selectUser);
  const role        = useAuthStore(selectUserRole);
  const { logout }  = useAuthStore();
  const [biometric, setBiometric] = useState(false);

  function handleLogout() {
    Alert.alert(
      "Sign Out",
      "Are you sure you want to sign out?",
      [
        { text: "Cancel",    style: "cancel" },
        {
          text: "Sign Out",
          style: "destructive",
          onPress: async () => {
            await logout();
            router.replace("/(auth)/login");
          },
        },
      ]
    );
  }

  const roleLabel =
    role === "FARMER"   ? "🌾 Farmer" :
    role === "CUSTOMER" ? "🛒 Customer" :
    role === "DRIVER"   ? "🚚 Driver" :
    role === "ADMIN"    ? "⚙️ Admin" : role ?? "";

  return (
    <ScrollView
      style={[styles.container, { paddingTop: insets.top }]}
      showsVerticalScrollIndicator={false}
      contentContainerStyle={{ paddingBottom: insets.bottom + 32 }}
    >
      {/* Header */}
      <View style={styles.header}>
        <Text style={styles.title}>Profile</Text>
      </View>

      {/* Avatar + name */}
      <View style={styles.avatarSection}>
        <View style={styles.avatar}>
          <Text style={styles.avatarText}>
            {user?.first_name?.[0] ?? "U"}{user?.last_name?.[0] ?? ""}
          </Text>
        </View>
        <Text style={styles.fullName}>{user?.first_name} {user?.last_name}</Text>
        <Text style={styles.email}>{user?.email}</Text>
        <View style={styles.roleBadge}>
          <Text style={styles.roleText}>{roleLabel}</Text>
        </View>
      </View>

      {/* Account */}
      <SectionHeader title="Account" />
      <View style={styles.section}>
        <ProfileRow label="Full Name"  value={`${user?.first_name} ${user?.last_name}`} />
        <ProfileRow label="Email"      value={user?.email} />
        <ProfileRow label="Phone"      value={user?.phone ?? "Not set"} />
        <ProfileRow
          label="Change Password"
          onPress={() => router.push("/(auth)/change-password" as any)}
        />
      </View>

      {/* Role-specific section */}
      {role === "FARMER" && (
        <>
          <SectionHeader title="Farmer Account" />
          <View style={styles.section}>
            <ProfileRow
              label="KYC Status"
              onPress={() => router.push("/(tabs)/kyc" as any)}
            />
            <ProfileRow
              label="Bank Details"
              onPress={() => router.push("/dashboard/bank-details" as any)}
            />
            <ProfileRow
              label="Earnings"
              onPress={() => router.push("/dashboard/earnings" as any)}
            />
          </View>
        </>
      )}

      {role === "CUSTOMER" && (
        <>
          <SectionHeader title="Customer Account" />
          <View style={styles.section}>
            <ProfileRow
              label="Saved Addresses"
              onPress={() => router.push("/profile/addresses" as any)}
            />
            <ProfileRow
              label="Wishlist"
              onPress={() => router.push("/shop/wishlist" as any)}
            />
          </View>
        </>
      )}

      {role === "DRIVER" && (
        <>
          <SectionHeader title="Driver Account" />
          <View style={styles.section}>
            <ProfileRow
              label="Vehicle Information"
              onPress={() => router.push("/profile/vehicle" as any)}
            />
            <ProfileRow
              label="Earnings"
              onPress={() => router.push("/(tabs)/earnings" as any)}
            />
          </View>
        </>
      )}

      {/* Security */}
      <SectionHeader title="Security" />
      <View style={styles.section}>
        <View style={styles.switchRow}>
          <Text style={styles.rowLabel}>Biometric Login</Text>
          <Switch
            value={biometric}
            onValueChange={setBiometric}
            trackColor={{ false: "#e5e5e5", true: BRAND_GREEN }}
            thumbColor="#fff"
          />
        </View>
        <ProfileRow
          label="Notifications"
          onPress={() => router.push("/notifications" as any)}
        />
      </View>

      {/* About */}
      <SectionHeader title="About" />
      <View style={styles.section}>
        <ProfileRow label="Version"        value="1.0.0" />
        <ProfileRow label="Privacy Policy" onPress={() => {}} />
        <ProfileRow label="Terms of Use"   onPress={() => {}} />
        <ProfileRow label="Support"        onPress={() => {}} />
      </View>

      {/* Sign out */}
      <View style={[styles.section, { marginTop: 8 }]}>
        <ProfileRow
          label="Sign Out"
          onPress={handleLogout}
          destructive
        />
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container:          { flex: 1, backgroundColor: "#fafafa" },
  header:             { paddingHorizontal: 16, paddingTop: 8, paddingBottom: 4 },
  title:              { fontSize: 24, fontWeight: "700", color: "#171717" },
  avatarSection:      { alignItems: "center", paddingVertical: 24 },
  avatar:             {
    width: 80, height: 80, borderRadius: 40,
    backgroundColor: BRAND_GREEN, alignItems: "center", justifyContent: "center",
    marginBottom: 12,
  },
  avatarText:         { fontSize: 28, fontWeight: "700", color: "#fff" },
  fullName:           { fontSize: 20, fontWeight: "700", color: "#171717" },
  email:              { fontSize: 13, color: "#737373", marginTop: 4 },
  roleBadge:          {
    marginTop: 8, backgroundColor: "#f0fdf4", paddingHorizontal: 14,
    paddingVertical: 5, borderRadius: 20,
  },
  roleText:           { fontSize: 13, fontWeight: "600", color: BRAND_GREEN },
  sectionHeader:      {
    fontSize: 11, fontWeight: "600", color: "#a3a3a3",
    textTransform: "uppercase", letterSpacing: 0.8,
    paddingHorizontal: 16, marginTop: 20, marginBottom: 6,
  },
  section:            { backgroundColor: "#fff", borderRadius: 14, marginHorizontal: 16 },
  row:                {
    flexDirection: "row", alignItems: "center", justifyContent: "space-between",
    paddingHorizontal: 16, paddingVertical: 14,
    borderBottomWidth: 1, borderBottomColor: "#f5f5f5",
  },
  rowLabel:           { fontSize: 14, color: "#171717" },
  rowLabelDestructive:{ color: "#dc2626" },
  rowValue:           { fontSize: 13, color: "#737373", maxWidth: "55%", textAlign: "right" },
  rowChevron:         { fontSize: 20, color: "#d4d4d4" },
  switchRow:          {
    flexDirection: "row", alignItems: "center", justifyContent: "space-between",
    paddingHorizontal: 16, paddingVertical: 10,
    borderBottomWidth: 1, borderBottomColor: "#f5f5f5",
  },
});
