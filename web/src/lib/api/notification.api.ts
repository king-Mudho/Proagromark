/**
 * lib/api/notification.api.ts
 */
import { api } from "@/lib/api-client";
import type { APIResponse, PaginatedResponse, Notification } from "@/types";

export const notificationApi = {
  list: (params?: { unread?: boolean; page?: number }) =>
    api.get<PaginatedResponse<Notification>>("/notifications/", { params }),

  getUnreadCount: () =>
    api.get<APIResponse<{ unread_count: number }>>("/notifications/unread-count/"),

  markRead: (ids?: string[], markAll?: boolean) =>
    api.post<APIResponse<{ marked_read: number }>>("/notifications/mark-read/", {
      notification_ids: ids,
      mark_all:         markAll ?? false,
    }),

  getDetail: (id: string) =>
    api.get<APIResponse<Notification>>(`/notifications/${id}/`),

  delete: (id: string) =>
    api.delete<APIResponse<null>>(`/notifications/${id}/`),
};
