/**
 * lib/api-client.ts
 * Centralized Axios instance for all API calls.
 * Handles: JWT injection, token refresh, error normalization, request IDs.
 */

import axios, {
  AxiosError,
  AxiosInstance,
  AxiosRequestConfig,
  InternalAxiosRequestConfig,
} from "axios";
import { v4 as uuidv4 } from "uuid";
import Cookies from "js-cookie";

const BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";

// ─── Token Storage ────────────────────────────────────────────────────────────

const ACCESS_TOKEN_KEY  = "pam_access";
const REFRESH_TOKEN_KEY = "pam_refresh";
const ROLE_COOKIE_KEY   = "pam_role";

export const tokenStorage = {
  getAccess: (): string | null => {
    if (typeof window === "undefined") return null;
    return localStorage.getItem(ACCESS_TOKEN_KEY);
  },
  getRefresh: (): string | null => {
    if (typeof window === "undefined") return null;
    return (
      localStorage.getItem(REFRESH_TOKEN_KEY) ||
      Cookies.get(REFRESH_TOKEN_KEY) ||
      null
    );
  },
  /**
   * Persist tokens after login.
   * - access  → localStorage only (short-lived, SPA use)
   * - refresh → localStorage + cookie (cookie read by Edge middleware)
   * - role    → cookie (read by Edge middleware for role-based redirects)
   */
  setTokens: (access: string, refresh: string, role?: string) => {
    localStorage.setItem(ACCESS_TOKEN_KEY,  access);
    localStorage.setItem(REFRESH_TOKEN_KEY, refresh);

    const cookieOpts = {
      expires:  7,
      secure:   process.env.NODE_ENV === "production",
      sameSite: "strict" as const,
    };
    Cookies.set(REFRESH_TOKEN_KEY, refresh, cookieOpts);

    // Write role so the Edge middleware can enforce role-based routing
    if (role) {
      Cookies.set(ROLE_COOKIE_KEY, role, cookieOpts);
    }
  },
  clearAll: () => {
    localStorage.removeItem(ACCESS_TOKEN_KEY);
    localStorage.removeItem(REFRESH_TOKEN_KEY);
    Cookies.remove(REFRESH_TOKEN_KEY);
    Cookies.remove(ROLE_COOKIE_KEY);
  },
};

// ─── API Client Instance ──────────────────────────────────────────────────────

const apiClient: AxiosInstance = axios.create({
  baseURL: `${BASE_URL}/api/v1`,
  timeout: 30_000,
  headers: {
    "Content-Type": "application/json",
    Accept: "application/json",
  },
});

// ─── Request Interceptor ──────────────────────────────────────────────────────

apiClient.interceptors.request.use(
  (config: InternalAxiosRequestConfig) => {
    const token = tokenStorage.getAccess();
    if (token) {
      config.headers["Authorization"] = `Bearer ${token}`;
    }
    config.headers["X-Request-ID"] = uuidv4();
    return config;
  },
  (error) => Promise.reject(error)
);

// ─── Refresh Token Logic ──────────────────────────────────────────────────────

let isRefreshing = false;
let refreshQueue: Array<{
  resolve: (token: string) => void;
  reject: (err: unknown) => void;
}> = [];

function processQueue(error: unknown, token: string | null) {
  refreshQueue.forEach(({ resolve, reject }) => {
    if (error) {
      reject(error);
    } else if (token) {
      resolve(token);
    }
  });
  refreshQueue = [];
}

async function refreshAccessToken(): Promise<string> {
  const refresh = tokenStorage.getRefresh();
  if (!refresh) throw new Error("No refresh token");

  const response = await axios.post(`${BASE_URL}/api/v1/auth/token/refresh/`, {
    refresh,
  });
  const { access, refresh: newRefresh } = response.data.data;
  tokenStorage.setTokens(access, newRefresh || refresh);
  return access;
}

// ─── Response Interceptor ─────────────────────────────────────────────────────

apiClient.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const originalRequest = error.config as InternalAxiosRequestConfig & {
      _retry?: boolean;
    };

    // 401 → try token refresh once
    if (error.response?.status === 401 && !originalRequest._retry) {
      if (isRefreshing) {
        return new Promise((resolve, reject) => {
          refreshQueue.push({ resolve, reject });
        }).then((token) => {
          originalRequest.headers["Authorization"] = `Bearer ${token}`;
          return apiClient(originalRequest);
        });
      }

      originalRequest._retry = true;
      isRefreshing = true;

      try {
        const newToken = await refreshAccessToken();
        processQueue(null, newToken);
        originalRequest.headers["Authorization"] = `Bearer ${newToken}`;
        return apiClient(originalRequest);
      } catch (refreshError) {
        processQueue(refreshError, null);
        tokenStorage.clearAll();
        if (typeof window !== "undefined") {
          window.location.href = "/auth/login?session=expired";
        }
        return Promise.reject(refreshError);
      } finally {
        isRefreshing = false;
      }
    }

    // Normalize error shape
    const apiError = {
      success: false,
      code: (error.response?.data as any)?.code || "network_error",
      message:
        (error.response?.data as any)?.message ||
        error.message ||
        "An unexpected error occurred.",
      errors: (error.response?.data as any)?.errors,
      status: error.response?.status,
    };

    return Promise.reject(apiError);
  }
);

export default apiClient;

// ─── Typed request helpers ────────────────────────────────────────────────────

export const api = {
  get: <T>(url: string, config?: AxiosRequestConfig) =>
    apiClient.get<T>(url, config).then((r) => r.data),

  post: <T>(url: string, data?: unknown, config?: AxiosRequestConfig) =>
    apiClient.post<T>(url, data, config).then((r) => r.data),

  put: <T>(url: string, data?: unknown, config?: AxiosRequestConfig) =>
    apiClient.put<T>(url, data, config).then((r) => r.data),

  patch: <T>(url: string, data?: unknown, config?: AxiosRequestConfig) =>
    apiClient.patch<T>(url, data, config).then((r) => r.data),

  delete: <T>(url: string, config?: AxiosRequestConfig) =>
    apiClient.delete<T>(url, config).then((r) => r.data),

  postForm: <T>(url: string, formData: FormData) =>
    apiClient
      .post<T>(url, formData, {
        headers: { "Content-Type": "multipart/form-data" },
      })
      .then((r) => r.data),
};
