/**
 * lib/api/advisory.api.ts
 */
import { api } from "@/lib/api-client";
import type { APIResponse, PaginatedResponse, AdvisoryTip, ChatMessage } from "@/types";

export interface ChatResponse {
  session_id:    string;
  session_title: string;
  message: {
    id:          string;
    role:        "assistant";
    content:     string;
    source:      "rule" | "ai" | "search" | "fallback";
    confidence:  number;
    article_ids: string[];
    created_at:  string;
  };
}

export const advisoryApi = {
  // Categories
  getCategories: () =>
    api.get<APIResponse<unknown[]>>("/advisory/categories/"),

  // Tips
  getTips: (limit?: number) =>
    api.get<APIResponse<AdvisoryTip[]>>("/advisory/tips/", { params: { limit } }),

  // Articles
  listArticles: (params?: { category?: string; search?: string; page?: number }) =>
    api.get<PaginatedResponse<unknown>>("/advisory/articles/", { params }),

  getArticle: (slug: string) =>
    api.get<APIResponse<unknown>>(`/advisory/articles/${slug}/`),

  markHelpful: (article_id: string, helpful: boolean) =>
    api.post<APIResponse<null>>("/advisory/articles/helpful/", { article_id, helpful }),

  // Chat
  ask: (question: string, session_id?: string) =>
    api.post<APIResponse<ChatResponse>>("/advisory/chat/ask/", { question, session_id }),

  listSessions: () =>
    api.get<APIResponse<unknown[]>>("/advisory/chat/"),

  getSession: (id: string) =>
    api.get<APIResponse<unknown>>(`/advisory/chat/${id}/`),

  deleteSession: (id: string) =>
    api.delete<APIResponse<null>>(`/advisory/chat/${id}/`),

  // Profile
  getProfile: () =>
    api.get<APIResponse<unknown>>("/advisory/profile/"),

  updateProfile: (data: Record<string, unknown>) =>
    api.patch<APIResponse<unknown>>("/advisory/profile/", data),
};
