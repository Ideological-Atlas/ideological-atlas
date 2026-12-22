import type { Me } from '@/lib/client/models/Me';
import { useAtlasStore } from '@/store/useAtlasStore';
import { useAuthStore } from '@/store/useAuthStore';

/**
 * Open a session and move the answers given as a guest into the account. They are only replaced by
 * the account's own once the server confirms them; otherwise AnswersSyncNotice offers to retry.
 */
export async function startSession(user: Me, access: string) {
  useAuthStore.getState().loginSuccess(user, access);
  useAtlasStore.getState().adoptAnswers(user.uuid);
  await useAtlasStore.getState().fetchAllData();
}
