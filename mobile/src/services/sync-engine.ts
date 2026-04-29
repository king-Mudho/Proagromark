/**
 * services/sync-engine.ts
 * Background sync engine for offline-first mobile.
 * Runs when network reconnects or app foregrounds.
 * Retries queued mutations in order, with backoff.
 */

import * as BackgroundFetch from "expo-background-fetch";
import * as TaskManager from "expo-task-manager";
import NetInfo from "@react-native-community/netinfo";
import { offlineQueue, mobileApiClient } from "./api-client";

const SYNC_TASK_NAME = "PROAGROMARK_BACKGROUND_SYNC";
const MAX_RETRY_ATTEMPTS = 5;

// ─── Sync Logic ───────────────────────────────────────────────────────────────

export async function runSync(): Promise<{ synced: number; failed: number }> {
  const netState = await NetInfo.fetch();
  if (!netState.isConnected) {
    return { synced: 0, failed: 0 };
  }

  const queue = offlineQueue.getAll();
  if (queue.length === 0) return { synced: 0, failed: 0 };

  let synced = 0;
  let failed = 0;

  for (const request of queue) {
    if (request.retry_count >= MAX_RETRY_ATTEMPTS) {
      // Give up — remove from queue after too many attempts
      offlineQueue.remove(request.id);
      failed++;
      continue;
    }

    try {
      await mobileApiClient.request({
        method: request.method as any,
        url: request.url,
        data: request.data,
      });
      offlineQueue.remove(request.id);
      synced++;
    } catch (error: any) {
      // Don't retry on 4xx client errors — these won't succeed later
      if (error.status && error.status >= 400 && error.status < 500) {
        offlineQueue.remove(request.id);
        failed++;
      } else {
        offlineQueue.incrementRetry(request.id);
        failed++;
      }
    }
  }

  return { synced, failed };
}

// ─── Background Task Registration ─────────────────────────────────────────────

TaskManager.defineTask(SYNC_TASK_NAME, async () => {
  try {
    await runSync();
    return BackgroundFetch.BackgroundFetchResult.NewData;
  } catch {
    return BackgroundFetch.BackgroundFetchResult.Failed;
  }
});

export async function registerBackgroundSync() {
  const status = await BackgroundFetch.getStatusAsync();

  if (
    status === BackgroundFetch.BackgroundFetchStatus.Restricted ||
    status === BackgroundFetch.BackgroundFetchStatus.Denied
  ) {
    console.warn("Background fetch is restricted/denied on this device.");
    return;
  }

  await BackgroundFetch.registerTaskAsync(SYNC_TASK_NAME, {
    minimumInterval: 15 * 60,    // every 15 minutes minimum
    stopOnTerminate: false,
    startOnBoot: true,
  });
}

export async function unregisterBackgroundSync() {
  const isRegistered = await TaskManager.isTaskRegisteredAsync(SYNC_TASK_NAME);
  if (isRegistered) {
    await BackgroundFetch.unregisterTaskAsync(SYNC_TASK_NAME);
  }
}

// ─── Network Listener — sync on reconnect ────────────────────────────────────

let syncUnsubscribe: (() => void) | null = null;

export function startNetworkSyncListener() {
  if (syncUnsubscribe) return; // already listening

  syncUnsubscribe = NetInfo.addEventListener(async (state) => {
    if (state.isConnected && offlineQueue.getAll().length > 0) {
      await runSync();
    }
  });
}

export function stopNetworkSyncListener() {
  if (syncUnsubscribe) {
    syncUnsubscribe();
    syncUnsubscribe = null;
  }
}
