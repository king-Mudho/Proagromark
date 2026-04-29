"use client";

import { useState, useRef, useEffect } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { motion, AnimatePresence } from "framer-motion";
import { Bell, CheckCheck, Trash2, X } from "lucide-react";
import { useAuthStore } from "@/store/auth.store";
import { notificationApi } from "@/lib/api/notification.api";
import type { Notification } from "@/types";

// ─── Type icon map ─────────────────────────────────────────────────────────────

const TYPE_ICONS: Record<string, string> = {
  ORDER_PLACED:      "🛒",
  ORDER_ACCEPTED:    "✅",
  ORDER_DISPATCHED:  "🚚",
  ORDER_DELIVERED:   "🎉",
  ORDER_CANCELLED:   "❌",
  ORDER_REJECTED:    "❌",
  PAYMENT_CONFIRMED: "💳",
  PAYMENT_FAILED:    "⚠️",
  KYC_APPROVED:      "✅",
  KYC_REJECTED:      "❌",
  LOW_STOCK:         "⚠️",
  NEW_DELIVERY_ASSIGNED: "🚚",
  GENERIC:           "🔔",
};

// ─── Notification Item ─────────────────────────────────────────────────────────

function NotificationItem({
  notification, onRead, onDelete,
}: {
  notification: Notification;
  onRead: (id: string) => void;
  onDelete: (id: string) => void;
}) {
  const icon = TYPE_ICONS[notification.type] || "🔔";
  const timeAgo = getTimeAgo(notification.created_at);

  return (
    <div
      className={`flex items-start gap-3 p-4 hover:bg-neutral-50 transition-colors border-b border-neutral-100 last:border-0 cursor-pointer ${
        !notification.is_read ? "bg-brand-50/30" : ""
      }`}
      onClick={() => !notification.is_read && onRead(notification.id)}
    >
      {/* Icon */}
      <div className="h-9 w-9 rounded-xl bg-white shadow-card flex items-center justify-center text-lg shrink-0 mt-0.5">
        {icon}
      </div>

      {/* Content */}
      <div className="flex-1 min-w-0">
        <p className={`text-sm leading-snug ${notification.is_read ? "text-neutral-700" : "text-neutral-900 font-medium"}`}>
          {notification.title}
        </p>
        <p className="text-xs text-neutral-500 mt-0.5 line-clamp-2">{notification.body}</p>
        <p className="text-xs text-neutral-400 mt-1">{timeAgo}</p>
      </div>

      {/* Unread dot + Delete */}
      <div className="flex flex-col items-end gap-2 shrink-0">
        {!notification.is_read && (
          <div className="h-2 w-2 rounded-full bg-brand-500" />
        )}
        <button
          onClick={(e) => { e.stopPropagation(); onDelete(notification.id); }}
          className="text-neutral-300 hover:text-error transition-colors opacity-0 group-hover:opacity-100"
        >
          <Trash2 className="h-3.5 w-3.5" />
        </button>
      </div>
    </div>
  );
}

// ─── Notification Bell ─────────────────────────────────────────────────────────

export function NotificationBell() {
  const [open, setOpen]         = useState(false);
  const panelRef                = useRef<HTMLDivElement>(null);
  const queryClient             = useQueryClient();
  const isAuthenticated         = useAuthStore((s) => s.isAuthenticated);

  // Unread count — poll every 30s
  const { data: countData } = useQuery({
    queryKey: ["notifications", "unread-count"],
    queryFn:  () => notificationApi.getUnreadCount(),
    enabled:  isAuthenticated,
    refetchInterval: 30_000,
  });

  const unreadCount = (countData as any)?.data?.unread_count ?? 0;

  // Full list — fetched only when panel opens
  const { data: listData, isLoading } = useQuery({
    queryKey: ["notifications", "list"],
    queryFn:  () => notificationApi.list({ page: 1 }),
    enabled:  isAuthenticated && open,
    staleTime: 1000 * 10,
  });

  const notifications: Notification[] = (listData as any)?.results ?? [];

  // Mutations
  const markReadMutation = useMutation({
    mutationFn: (ids: string[]) => notificationApi.markRead(ids),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["notifications"] });
    },
  });

  const markAllMutation = useMutation({
    mutationFn: () => notificationApi.markRead([], true),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["notifications"] });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => notificationApi.delete(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["notifications"] });
    },
  });

  // Close on outside click
  useEffect(() => {
    function handleClick(e: MouseEvent) {
      if (panelRef.current && !panelRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    }
    if (open) document.addEventListener("mousedown", handleClick);
    return () => document.removeEventListener("mousedown", handleClick);
  }, [open]);

  if (!isAuthenticated) return null;

  return (
    <div className="relative" ref={panelRef}>
      {/* Bell button */}
      <button
        onClick={() => setOpen(!open)}
        className="relative h-9 w-9 rounded-xl hover:bg-neutral-100 flex items-center justify-center text-neutral-600 transition-colors"
        aria-label={`Notifications ${unreadCount > 0 ? `(${unreadCount} unread)` : ""}`}
      >
        <Bell className="h-5 w-5" />
        {unreadCount > 0 && (
          <motion.span
            initial={{ scale: 0 }}
            animate={{ scale: 1 }}
            className="absolute -top-1 -right-1 h-4 w-4 rounded-full bg-error text-white text-2xs font-bold flex items-center justify-center"
          >
            {unreadCount > 9 ? "9+" : unreadCount}
          </motion.span>
        )}
      </button>

      {/* Dropdown panel */}
      <AnimatePresence>
        {open && (
          <motion.div
            initial={{ opacity: 0, y: -8, scale: 0.97 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -8, scale: 0.97 }}
            transition={{ duration: 0.15 }}
            className="absolute right-0 top-full mt-2 w-80 card shadow-modal z-50 overflow-hidden"
          >
            {/* Header */}
            <div className="flex items-center justify-between px-4 py-3 border-b border-neutral-100">
              <h3 className="font-display font-semibold text-neutral-900 text-sm">
                Notifications
                {unreadCount > 0 && (
                  <span className="ml-1.5 badge bg-brand-100 text-brand-700 text-2xs">
                    {unreadCount} new
                  </span>
                )}
              </h3>
              <div className="flex items-center gap-2">
                {unreadCount > 0 && (
                  <button
                    onClick={() => markAllMutation.mutate()}
                    className="text-xs text-brand-600 hover:text-brand-700 font-medium flex items-center gap-1"
                  >
                    <CheckCheck className="h-3.5 w-3.5" />
                    All read
                  </button>
                )}
                <button onClick={() => setOpen(false)} className="text-neutral-400 hover:text-neutral-600">
                  <X className="h-4 w-4" />
                </button>
              </div>
            </div>

            {/* List */}
            <div className="max-h-80 overflow-y-auto scrollbar-thin">
              {isLoading ? (
                <div className="space-y-px">
                  {Array.from({ length: 4 }).map((_, i) => (
                    <div key={i} className="flex items-start gap-3 p-4 border-b border-neutral-100">
                      <div className="skeleton h-9 w-9 rounded-xl shrink-0" />
                      <div className="flex-1 space-y-1.5">
                        <div className="skeleton h-3.5 w-3/4 rounded" />
                        <div className="skeleton h-3 w-full rounded" />
                        <div className="skeleton h-3 w-1/2 rounded" />
                      </div>
                    </div>
                  ))}
                </div>
              ) : notifications.length === 0 ? (
                <div className="flex flex-col items-center justify-center py-10 text-center">
                  <Bell className="h-8 w-8 text-neutral-200 mb-3" />
                  <p className="text-sm font-medium text-neutral-700">All caught up!</p>
                  <p className="text-xs text-neutral-400 mt-1">No notifications yet.</p>
                </div>
              ) : (
                notifications.map((n) => (
                  <div key={n.id} className="group">
                    <NotificationItem
                      notification={n}
                      onRead={(id) => markReadMutation.mutate([id])}
                      onDelete={(id) => deleteMutation.mutate(id)}
                    />
                  </div>
                ))
              )}
            </div>

            {/* Footer */}
            {notifications.length > 0 && (
              <div className="border-t border-neutral-100 px-4 py-2 text-center">
                <a href="/notifications" className="text-xs text-brand-600 hover:text-brand-700 font-medium">
                  View all notifications →
                </a>
              </div>
            )}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

// ─── Helpers ──────────────────────────────────────────────────────────────────

function getTimeAgo(dateStr: string): string {
  const now  = Date.now();
  const then = new Date(dateStr).getTime();
  const diff = Math.floor((now - then) / 1000);

  if (diff < 60)    return "just now";
  if (diff < 3600)  return `${Math.floor(diff / 60)}m ago`;
  if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`;
  return `${Math.floor(diff / 86400)}d ago`;
}
