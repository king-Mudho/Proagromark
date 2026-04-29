/**
 * services/api-client.ts
 * Mobile Axios client with:
 * - Secure token storage (expo-secure-store)
 * - Offline request queuing (MMKV)
 * - Token refresh
 * - Network awareness
 */

import axios, {
  AxiosError,
  AxiosInstance,
  InternalAxiosRequestConfig,
} from "axios";
import * as SecureStore from "expo-secure-store";
import { MMKV } from "react-native-mmkv";
import NetInfo from "@react-native-community/netinfo";

const BASE_URL = process.env.EXPO_PUBLIC_API_BASE_URL || "http://localhost:8000";

// ─── Secure Token Storage ────────────────────────────────────────────────────

const TOKEN_KEYS = {
  ACCESS: "pam_access_token",
  REFRESH: "pam_refresh_token",
};

export const secureTokenStorage = {
  getAccess: () => SecureStore.getItemAsync(TOKEN_KEYS.ACCESS),
  getRefresh: () => SecureStore.getItemAsync(TOKEN_KEYS.REFRESH),
  setTokens: async (access: string, refresh: string) => {
    await SecureStore.setItemAsync(TOKEN_KEYS.ACCESS, access);
    await SecureStore.setItemAsync(TOKEN_KEYS.REFRESH, refresh);
  },
  clearAll: async () => {
    await SecureStore.deleteItemAsync(TOKEN_KEYS.ACCESS);
    await SecureStore.deleteItemAsync(TOKEN_KEYS.REFRESH);
  },
};

// ─── Offline Queue (MMKV) ────────────────────────────────────────────────────

export const mmkv = new MMKV({ id: "proagromark-storage" });

export interface QueuedRequest {
  id: string;
  method: string;
  url: string;
  data?: unknown;
  headers?: Record<string, string>;
  created_at: number;
  retry_count: number;
}

export const offlineQueue = {
  getAll: (): QueuedRequest[] => {
    try {
      const raw = mmkv.getString("offline_queue");
      return raw ? JSON.parse(raw) : [];
    } catch {
      return [];
    }
  },

  add: (request: Omit<QueuedRequest, "id" | "created_at" | "retry_count">) => {
    const queue = offlineQueue.getAll();
    const entry: QueuedRequest = {
      ...request,
      id: `${Date.now()}-${Math.random().toString(36).slice(2)}`,
      created_at: Date.now(),
      retry_count: 0,
    };
    queue.push(entry);
    mmkv.set("offline_queue", JSON.stringify(queue));
    return entry.id;
  },

  remove: (id: string) => {
    const queue = offlineQueue.getAll().filter((r) => r.id !== id);
    mmkv.set("offline_queue", JSON.stringify(queue));
  },

  incrementRetry: (id: string) => {
    const queue = offlineQueue.getAll().map((r) =>
      r.id === id ? { ...r, retry_count: r.retry_count + 1 } : r
    );
    mmkv.set("offline_queue", JSON.stringify(queue));
  },

  clear: () => mmkv.delete("offline_queue"),
};

// ─── Mobile API Client ───────────────────────────────────────────────────────

const mobileApiClient: AxiosInstance = axios.create({
  baseURL: `${BASE_URL}/api/v1`,
  timeout: 30_000,
  headers: {
    "Content-Type": "application/json",
    Accept: "application/json",
  },
});

// ─── Request Interceptor ──────────────────────────────────────────────────────

mobileApiClient.interceptors.request.use(async (config: InternalAxiosRequestConfig) => {
  const token = await secureTokenStorage.getAccess();
  if (token) {
    config.headers["Authorization"] = `Bearer ${token}`;
  }
  return config;
});

// ─── Token Refresh ────────────────────────────────────────────────────────────

let isRefreshing = false;
let refreshQueue: Array<{ resolve: (t: string) => void; reject: (e: unknown) => void }> = [];

function processQueue(error: unknown, token: string | null) {
  refreshQueue.forEach(({ resolve, reject }) => (error ? reject(error) : resolve(token!)));
  refreshQueue = [];
}

mobileApiClient.interceptors.response.use(
  (r) => r,
  async (error: AxiosError) => {
    const originalRequest = error.config as InternalAxiosRequestConfig & { _retry?: boolean };

    if (error.response?.status === 401 && !originalRequest._retry) {
      if (isRefreshing) {
        return new Promise((resolve, reject) => {
          refreshQueue.push({ resolve, reject });
        }).then((token) => {
          originalRequest.headers["Authorization"] = `Bearer ${token}`;
          return mobileApiClient(originalRequest);
        });
      }

      originalRequest._retry = true;
      isRefreshing = true;

      try {
        const refresh = await secureTokenStorage.getRefresh();
        if (!refresh) throw new Error("No refresh token");

        const res = await axios.post(`${BASE_URL}/api/v1/auth/token/refresh/`, { refresh });
        const { access, refresh: newRefresh } = res.data.data;
        await secureTokenStorage.setTokens(access, newRefresh || refresh);
        processQueue(null, access);
        originalRequest.headers["Authorization"] = `Bearer ${access}`;
        return mobileApiClient(originalRequest);
      } catch (err) {
        processQueue(err, null);
        await secureTokenStorage.clearAll();
        // Navigate to login — handled by auth store subscriber
        return Promise.reject(err);
      } finally {
        isRefreshing = false;
      }
    }

    return Promise.reject({
      success: false,
      code: (error.response?.data as any)?.code || "network_error",
      message: (error.response?.data as any)?.message || error.message,
      errors: (error.response?.data as any)?.errors,
      status: error.response?.status,
    });
  }
);

// ─── Offline-aware request wrapper ────────────────────────────────────────────

export async function apiRequest<T>(
  method: "get" | "post" | "put" | "patch" | "delete",
  url: string,
  data?: unknown,
  options?: { queueIfOffline?: boolean }
): Promise<T> {
  const netState = await NetInfo.fetch();

  if (!netState.isConnected && options?.queueIfOffline) {
    // Queue for later sync
    offlineQueue.add({ method, url, data: data as unknown });
    throw { code: "offline_queued", message: "Request queued for sync when online." };
  }

  const response = await mobileApiClient.request<T>({ method, url, data });
  return response.data;
}

export default mobileApiClient;
