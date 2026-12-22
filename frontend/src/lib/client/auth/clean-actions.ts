import { useAuthStore } from '@/store/useAuthStore';
import { refreshAuthTokenAction, logoutAction as logoutServerAction } from '@/actions/auth';

export type RefreshResult = { success: true } | { success: false; reason: 'unauthorized' | 'unavailable' };

export async function logoutAction() {
  await logoutServerAction();
  return { success: true };
}

let refreshing: Promise<RefreshResult> | undefined;

/** Renew the access token once for every caller waiting on it. */
export function refreshAuthTokenClean(): Promise<RefreshResult> {
  refreshing ??= (async (): Promise<RefreshResult> => {
    try {
      const result = await refreshAuthTokenAction();
      if (result.success) {
        useAuthStore.getState().setAccessToken(result.access);
        return { success: true };
      }
      if (result.reason === 'unauthorized') useAuthStore.getState().expireSession();
      return result;
    } catch (error) {
      console.error('Session could not be renewed:', error instanceof Error ? error.name : 'unknown');
      return { success: false, reason: 'unavailable' };
    }
  })().finally(() => {
    refreshing = undefined;
  });
  return refreshing;
}
