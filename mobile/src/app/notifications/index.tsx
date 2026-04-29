/**
 * app/notifications/index.tsx (Mobile)
 * Full notification center with mark-read, delete, and deep-link navigation.
 * Also registers Expo push token with the backend on mount.
 */

import React, { useEffect, useState } from "react";
import {
  View, Text, StyleSheet, FlatList,
  TouchableOpacity, Alert, RefreshControl,
  ActivityIndicator, Platform,
} from "react-native";
import { router } from "expo-router";
import * as ExpoNotifications from "expo-notifications";
import * as Device from "expo-device";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import Toast from "react-native-toast-message";
import { useAuthStore } from "@/store/auth.store";
import { notificationService } from "@/services/notification.service";
import { authService } from "@/services/auth.service";
import type { Notification } from "@/types";

const BRAND_GREEN = "#16a34a";

const TYPE_ICONS: Record<string, string> = {
  ORDER_PLACED:          "🛒",
  ORDER_ACCEPTED:        "✅",
  ORDER_DISPATCHED:      "🚚",
  ORDER_DELIVERED:       "🎉",
  ORDER_CANCELLED:       "❌",
  PAYMENT_CONFIRMED:     "💳",
  PAYMENT_FAILED:        "⚠️",
  KYC_APPROVED:          "✅",
  KYC_REJECTED:          "❌",
  LOW_STOCK:             "⚠️",
  NEW_DELIVERY_ASSIGNED: "🚚",
  GENERIC:               "🔔",
};

// ─── Push token registration ─────────────────────────────────────────────────

async function registerPushToken() {
  if (!Device.isDevice) return;

  const { status: existingStatus } = await ExpoNotifications.getPermissionsAsync();
  let finalStatus = existingStatus;

  if (existingStatus !== "granted") {
    const { status } = await ExpoNotifications.requestPermissionsAsync();
    finalStatus = status;
  }

  if (finalStatus !== "granted") return;

  const tokenData = await ExpoNotifications.getExpoPushTokenAsync({
    projectId: "your-eas-project-id",
  });

  try {
    await authService.updateFCMToken(tokenData.data);
  } catch (e) {
    // Silent — token will be registered on next app open
  }

  ExpoNotifications.setNotificationHandler({
    handleNotification: async () => ({
      shouldShowAlert: true,
      shouldPlaySound: true,
      shouldSetBadge:  true,
    }),
  });
}

// ─── Time helper ─────────────────────────────────────────────────────────────

function timeAgo(dateStr: string): string {
  const diff = Math.floor((Date.now() - new Date(dateStr).getTime()) / 1000);
  if (diff < 60)    return "just now";
  if (diff < 3600)  return `${Math.floor(diff / 60)}m ago`;
  if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`;
  return `${Math.floor(diff / 86400)}d ago`;
}

// ─── Notification Row ─────────────────────────────────────────────────────────

function NotificationRow({
  item, onRead, onDelete,
}: { item: Notification; onRead: () => void; onDelete: () => void }) {
  const icon = TYPE_ICONS[item.type] || "🔔";

  function handlePress() {
    if (!item.is_read) onRead();
    // Deep link navigation
    if (item.deep_link) {
      try {
        router.push(item.deep_link as any);
      } catch (e) {
        // ignore invalid routes
      }
    }
  }

  return (
    <TouchableOpacity
      style={[styles.row, !item.is_read && styles.rowUnread]}
      onPress={handlePress}
      onLongPress={() =>
        Alert.alert("Delete Notification", "Remove this notification?", [
          { text: "Cancel", style: "cancel" },
          { text: "Delete", style: "destructive", onPress: onDelete },
        ])
      }
      activeOpacity={0.75}
    >
      {/* Icon */}
      <View style={styles.iconWrap}>
        <Text style={styles.iconEmoji}>{icon}</Text>
      </View>

      {/* Content */}
      <View style={styles.content}>
        <Text style={[styles.title, !item.is_read && styles.titleUnread]} numberOfLines={1}>
          {item.title}
        </Text>
        <Text style={styles.body} numberOfLines={2}>{item.body}</Text>
        <Text style={styles.time}>{timeAgo(item.created_at)}</Text>
      </View>

      {/* Unread dot */}
      {!item.is_read && <View style={styles.dot} />}
    </TouchableOpacity>
  );
}

// ─── Main Screen ──────────────────────────────────────────────────────────────

export default function NotificationsScreen() {
  const insets      = useSafeAreaInsets();
  const queryClient = useQueryClient();
  const isAuth      = useAuthStore((s) => s.isAuthenticated);
  const [tab, setTab] = useState<"all" | "unread">("all");

  // Register push token on mount
  useEffect(() => {
    if (isAuth) registerPushToken();
  }, [isAuth]);

  const { data, isLoading, refetch, isRefetching } = useQuery({
    queryKey: ["notifications", tab],
    queryFn:  () => notificationService.list({ unread: tab === "unread" }),
    enabled:  isAuth,
  });

  const notifications: Notification[] = (data as any)?.results ?? [];

  const markReadMutation = useMutation({
    mutationFn: (ids: string[]) => notificationService.markRead(ids),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["notifications"] }),
  });

  const markAllMutation = useMutation({
    mutationFn: () => notificationService.markRead([], true),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["notifications"] });
      Toast.show({ type: "success", text1: "All notifications marked as read." });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => notificationService.delete(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["notifications"] }),
  });

  const unreadCount = notifications.filter((n) => !n.is_read).length;

  return (
    <View style={[styles.container, { paddingTop: insets.top }]}>
      {/* Header */}
      <View style={styles.header}>
        <Text style={styles.title2}>Notifications</Text>
        {unreadCount > 0 && (
          <TouchableOpacity onPress={() => markAllMutation.mutate()} disabled={markAllMutation.isPending}>
            <Text style={styles.markAllBtn}>Mark all read</Text>
          </TouchableOpacity>
        )}
      </View>

      {/* Tabs */}
      <View style={styles.tabs}>
        {(["all", "unread"] as const).map((t) => (
          <TouchableOpacity
            key={t}
            style={[styles.tab, tab === t && styles.tabActive]}
            onPress={() => setTab(t)}
          >
            <Text style={[styles.tabText, tab === t && styles.tabTextActive]}>
              {t === "all" ? "All" : `Unread ${unreadCount > 0 ? `(${unreadCount})` : ""}`}
            </Text>
          </TouchableOpacity>
        ))}
      </View>

      <FlatList
        data={notifications}
        keyExtractor={(item) => item.id}
        showsVerticalScrollIndicator={false}
        contentContainerStyle={{ paddingBottom: 100 }}
        refreshControl={
          <RefreshControl refreshing={isRefetching} onRefresh={refetch} tintColor={BRAND_GREEN} />
        }
        renderItem={({ item }) => (
          <NotificationRow
            item={item}
            onRead={() => markReadMutation.mutate([item.id])}
            onDelete={() => deleteMutation.mutate(item.id)}
          />
        )}
        ListEmptyComponent={
          isLoading ? (
            <ActivityIndicator color={BRAND_GREEN} style={{ marginTop: 60 }} />
          ) : (
            <View style={styles.empty}>
              <Text style={styles.emptyEmoji}>🔔</Text>
              <Text style={styles.emptyTitle}>No notifications yet</Text>
              <Text style={styles.emptySubtitle}>
                {tab === "unread" ? "You're all caught up!" : "Notifications will appear here as you use the app."}
              </Text>
            </View>
          )
        }
        ItemSeparatorComponent={() => <View style={styles.separator} />}
      />
    </View>
  );
}

// ─── Styles ───────────────────────────────────────────────────────────────────

const styles = StyleSheet.create({
  container:      { flex: 1, backgroundColor: "#fafafa" },
  header:         { flexDirection: "row", justifyContent: "space-between", alignItems: "center", paddingHorizontal: 16, paddingTop: 8, paddingBottom: 4 },
  title2:         { fontSize: 24, fontWeight: "700", color: "#171717" },
  markAllBtn:     { fontSize: 13, fontWeight: "600", color: BRAND_GREEN },
  tabs:           { flexDirection: "row", paddingHorizontal: 16, paddingVertical: 12, gap: 8 },
  tab:            { paddingHorizontal: 16, paddingVertical: 8, borderRadius: 20, backgroundColor: "#f5f5f5" },
  tabActive:      { backgroundColor: BRAND_GREEN },
  tabText:        { fontSize: 13, fontWeight: "600", color: "#737373" },
  tabTextActive:  { color: "#fff" },
  row:            { flexDirection: "row", alignItems: "flex-start", padding: 14, backgroundColor: "#fff" },
  rowUnread:      { backgroundColor: "#f0fdf4" },
  iconWrap:       { width: 40, height: 40, borderRadius: 12, backgroundColor: "#fff", shadowColor: "#000", shadowOffset: { width: 0, height: 1 }, shadowOpacity: 0.06, elevation: 2, alignItems: "center", justifyContent: "center", marginRight: 12, flexShrink: 0 },
  iconEmoji:      { fontSize: 20 },
  content:        { flex: 1, minWidth: 0 },
  title:          { fontSize: 14, fontWeight: "500", color: "#525252", lineHeight: 20 },
  titleUnread:    { fontWeight: "700", color: "#171717" },
  body:           { fontSize: 13, color: "#737373", marginTop: 2, lineHeight: 18 },
  time:           { fontSize: 11, color: "#a3a3a3", marginTop: 4 },
  dot:            { width: 8, height: 8, borderRadius: 4, backgroundColor: BRAND_GREEN, marginLeft: 8, marginTop: 6, flexShrink: 0 },
  separator:      { height: 1, backgroundColor: "#f5f5f5" },
  empty:          { alignItems: "center", paddingTop: 60, paddingHorizontal: 32 },
  emptyEmoji:     { fontSize: 48, marginBottom: 12 },
  emptyTitle:     { fontSize: 18, fontWeight: "700", color: "#171717" },
  emptySubtitle:  { fontSize: 13, color: "#737373", textAlign: "center", marginTop: 6 },
});
