/**
 * services/notification.service.ts (Mobile)
 */
import { apiRequest } from "./api-client";
import type { APIResponse, PaginatedResponse, Notification } from "@/types";

export const notificationService = {
  list: (params?: { unread?: boolean; page?: number }) =>
    apiRequest<PaginatedResponse<Notification>>("get", "/notifications/", params),

  getUnreadCount: () =>
    apiRequest<APIResponse<{ unread_count: number }>>("get", "/notifications/unread-count/"),

  markRead: (ids?: string[], markAll?: boolean) =>
    apiRequest<APIResponse<{ marked_read: number }>>("post", "/notifications/mark-read/", {
      notification_ids: ids ?? [],
      mark_all:         markAll ?? false,
    }),

  delete: (id: string) =>
    apiRequest<APIResponse<null>>("delete", `/notifications/${id}/`),
};
