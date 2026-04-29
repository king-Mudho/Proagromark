"use client";

/**
 * app/notifications/page.tsx
 * Full notification center — all channels, mark-read, delete.
 */

import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { motion, AnimatePresence } from "framer-motion";
import { Bell, CheckCheck, Trash2, Filter } from "lucide-react";
import toast from "react-hot-toast";
import { notificationApi } from "@/lib/api/notification.api";
import { QK } from "@/lib/query-keys";
import type { Notification } from "@/types";

const TYPE_ICON: Record<string, string> = {
  ORDER_PLACED:       "🛒", ORDER_ACCEPTED:    "✅", ORDER_PROCESSING:  "⚙️",
  ORDER_READY:        "📦", ORDER_DISPATCHED:  "🚚", ORDER_DELIVERED:   "🎉",
  ORDER_CANCELLED:    "❌", ORDER_REJECTED:    "❌", PAYMENT_CONFIRMED: "💳",
  PAYMENT_FAILED:     "⚠️", DELIVERY_ASSIGNED: "🏍️", DELIVERY_DELIVERED:"🎉",
  KYC_SUBMITTED:      "📋", KYC_APPROVED:      "✅", KYC_REJECTED:      "❌",
  LOW_STOCK:          "⚠️", NEW_DELIVERY_ASSIGNED: "🏍️", SYSTEM_ALERT:  "🔔",
  GENERIC:            "🔔",
};

function timeAgo(dateStr: string): string {
  const diff = (Date.now() - new Date(dateStr).getTime()) / 1000;
  if (diff < 60)    return "just now";
  if (diff < 3600)  return `${Math.floor(diff / 60)}m ago`;
  if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`;
  return `${Math.floor(diff / 86400)}d ago`;
}

function NotifRow({
  notif,
  onMarkRead,
  onDelete,
}: {
  notif: Notification;
  onMarkRead: (id: string) => void;
  onDelete:   (id: string) => void;
}) {
  return (
    <motion.div
      layout
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, x: -20 }}
      className={`flex items-start gap-4 px-6 py-4 border-b border-neutral-100 transition-colors
        ${notif.is_read ? "bg-white" : "bg-brand-50/40"}`}
    >
      {/* Unread dot */}
      <div className="mt-1 shrink-0">
        {!notif.is_read && (
          <span className="block h-2 w-2 rounded-full bg-brand-600" />
        )}
        {notif.is_read && (
          <span className="block h-2 w-2 rounded-full bg-transparent" />
        )}
      </div>

      {/* Icon */}
      <span className="text-2xl shrink-0">{TYPE_ICON[notif.type] ?? "🔔"}</span>

      {/* Content */}
      <div className="flex-1 min-w-0">
        <p className={`text-sm ${notif.is_read ? "text-neutral-700" : "text-neutral-900 font-medium"}`}>
          {notif.title}
        </p>
        <p className="text-sm text-neutral-500 mt-0.5 line-clamp-2">{notif.body}</p>
        <p className="text-xs text-neutral-400 mt-1.5">{timeAgo(notif.created_at)}</p>
      </div>

      {/* Actions */}
      <div className="flex items-center gap-1 shrink-0">
        {!notif.is_read && (
          <button
            onClick={() => onMarkRead(notif.id)}
            title="Mark as read"
            className="h-8 w-8 rounded-lg hover:bg-neutral-100 flex items-center justify-center transition-colors"
          >
            <CheckCheck className="h-4 w-4 text-neutral-400" />
          </button>
        )}
        <button
          onClick={() => onDelete(notif.id)}
          title="Delete"
          className="h-8 w-8 rounded-lg hover:bg-error-light flex items-center justify-center transition-colors"
        >
          <Trash2 className="h-4 w-4 text-neutral-400 hover:text-error" />
        </button>
      </div>
    </motion.div>
  );
}

export default function NotificationsPage() {
  const queryClient  = useQueryClient();
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [page, setPage] = useState(1);

  const { data, isLoading } = useQuery({
    queryKey: QK.notifications.list(unreadOnly),
    queryFn:  () => notificationApi.list({ unread: unreadOnly || undefined, page }),
    refetchInterval: 30_000,
  });

  const notifications: Notification[] = (data as any)?.results ?? [];
  const totalCount    = (data as any)?.count ?? 0;
  const totalPages    = (data as any)?.total_pages ?? 1;

  const markReadMutation = useMutation({
    mutationFn: (ids: string[]) => notificationApi.markRead(ids),
    onSuccess:  () => {
      queryClient.invalidateQueries({ queryKey: QK.notifications.list() });
      queryClient.invalidateQueries({ queryKey: QK.notifications.unreadCount() });
    },
  });

  const markAllMutation = useMutation({
    mutationFn: () => notificationApi.markRead(undefined, true),
    onSuccess:  () => {
      toast.success("All notifications marked as read.");
      queryClient.invalidateQueries({ queryKey: QK.notifications.list() });
      queryClient.invalidateQueries({ queryKey: QK.notifications.unreadCount() });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => notificationApi.delete(id),
    onSuccess:  () => {
      queryClient.invalidateQueries({ queryKey: QK.notifications.list() });
    },
    onError: () => toast.error("Failed to delete notification."),
  });

  const unreadCount = notifications.filter((n) => !n.is_read).length;

  return (
    <div className="container-app py-8 max-w-3xl">
      {/* Header */}
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-display-md text-neutral-900 flex items-center gap-2">
            <Bell className="h-6 w-6 text-brand-600" />
            Notifications
          </h1>
          {unreadCount > 0 && (
            <p className="text-sm text-neutral-500 mt-1">
              {unreadCount} unread notification{unreadCount !== 1 ? "s" : ""}
            </p>
          )}
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={() => setUnreadOnly((v) => !v)}
            className={`btn-sm gap-1.5 ${unreadOnly ? "btn-primary" : "btn-secondary"}`}
          >
            <Filter className="h-3.5 w-3.5" />
            {unreadOnly ? "Unread only" : "All"}
          </button>
          {unreadCount > 0 && (
            <button
              onClick={() => markAllMutation.mutate()}
              disabled={markAllMutation.isPending}
              className="btn-sm btn-secondary gap-1.5"
            >
              <CheckCheck className="h-3.5 w-3.5" />
              Mark all read
            </button>
          )}
        </div>
      </div>

      {/* List */}
      <div className="card overflow-hidden">
        {isLoading ? (
          Array.from({ length: 5 }).map((_, i) => (
            <div key={i} className="flex items-start gap-4 px-6 py-4 border-b border-neutral-100">
              <div className="skeleton h-2 w-2 rounded-full mt-2 shrink-0" />
              <div className="skeleton h-8 w-8 rounded-lg shrink-0" />
              <div className="flex-1 space-y-2">
                <div className="skeleton h-4 w-3/4 rounded" />
                <div className="skeleton h-3 w-full rounded" />
              </div>
            </div>
          ))
        ) : notifications.length === 0 ? (
          <div className="py-16 text-center">
            <Bell className="h-10 w-10 text-neutral-200 mx-auto mb-3" />
            <p className="text-neutral-500 text-sm font-medium">
              {unreadOnly ? "No unread notifications" : "No notifications yet"}
            </p>
            <p className="text-neutral-400 text-xs mt-1">
              {unreadOnly
                ? "You're all caught up."
                : "Important updates about your orders and account will appear here."}
            </p>
          </div>
        ) : (
          <AnimatePresence mode="popLayout">
            {notifications.map((notif) => (
              <NotifRow
                key={notif.id}
                notif={notif}
                onMarkRead={(id) => markReadMutation.mutate([id])}
                onDelete={(id) => deleteMutation.mutate(id)}
              />
            ))}
          </AnimatePresence>
        )}

        {/* Pagination */}
        {totalPages > 1 && (
          <div className="flex items-center justify-between px-6 py-3 border-t border-neutral-100">
            <p className="text-xs text-neutral-500">
              Page {page} of {totalPages} · {totalCount} total
            </p>
            <div className="flex gap-2">
              <button
                disabled={page === 1}
                onClick={() => setPage((p) => p - 1)}
                className="btn-sm btn-secondary disabled:opacity-40"
              >← Prev</button>
              <button
                disabled={page >= totalPages}
                onClick={() => setPage((p) => p + 1)}
                className="btn-sm btn-secondary disabled:opacity-40"
              >Next →</button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
