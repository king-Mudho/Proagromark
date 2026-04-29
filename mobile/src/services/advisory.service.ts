/**
 * services/advisory.service.ts (Mobile)
 */
import { apiRequest } from "./api-client";
import type { APIResponse, PaginatedResponse, AdvisoryTip, ChatMessage } from "@/types";

export const advisoryService = {
  getCategories: () =>
    apiRequest<APIResponse<unknown[]>>("get", "/advisory/categories/"),

  getTips: (limit?: number) =>
    apiRequest<APIResponse<AdvisoryTip[]>>("get", "/advisory/tips/", { limit }),

  listArticles: (params?: { category?: string; search?: string }) =>
    apiRequest<PaginatedResponse<unknown>>("get", "/advisory/articles/", params),

  getArticle: (slug: string) =>
    apiRequest<APIResponse<unknown>>("get", `/advisory/articles/${slug}/`),

  markHelpful: (article_id: string, helpful: boolean) =>
    apiRequest<APIResponse<null>>("post", "/advisory/articles/helpful/", { article_id, helpful }),

  ask: (question: string, session_id?: string) =>
    apiRequest<APIResponse<{
      session_id: string;
      session_title: string;
      message: { role: string; content: string; source: string; confidence: number; article_ids: string[]; created_at: string; };
    }>>("post", "/advisory/chat/ask/", { question, session_id }),

  listSessions: () =>
    apiRequest<APIResponse<unknown[]>>("get", "/advisory/chat/"),

  getSession: (id: string) =>
    apiRequest<APIResponse<unknown>>("get", `/advisory/chat/${id}/`),

  deleteSession: (id: string) =>
    apiRequest<APIResponse<null>>("delete", `/advisory/chat/${id}/`),

  getProfile: () =>
    apiRequest<APIResponse<unknown>>("get", "/advisory/profile/"),

  updateProfile: (data: Record<string, unknown>) =>
    apiRequest<APIResponse<unknown>>("patch", "/advisory/profile/", data),
};
