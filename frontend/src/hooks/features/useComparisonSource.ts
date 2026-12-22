import { useMemo, useSyncExternalStore } from 'react';
import { useAtlasStore } from '@/store/useAtlasStore';
import { useAuthStore } from '@/store/useAuthStore';
import { hasPendingAnswers } from '@/store/slices/syncSlice';
import type { AtlasStore } from '@/types/atlas';

const REMOTE_SOURCE = {};

/** Local answers in the shape every affinity and snapshot endpoint accepts. */
export function answersPayload({ answers, conditionerAnswers }: Pick<AtlasStore, 'answers' | 'conditionerAnswers'>) {
  return {
    axis: Object.entries(answers).map(([uuid, answer]) => ({
      uuid,
      value: answer.is_indifferent ? null : answer.value,
      margin_left: answer.margin_left ?? 0,
      margin_right: answer.margin_right ?? 0,
      is_indifferent: answer.is_indifferent ?? false,
    })),
    conditioners: Object.entries(conditionerAnswers).map(([uuid, value]) => ({ uuid, value })),
  };
}

/** Whether the account holds the same answers as this device, so the API can read them itself. */
export function useAnswersAreRemote() {
  const isAuthenticated = useAuthStore(s => s.isAuthenticated);
  const pending = useAtlasStore(hasPendingAnswers);
  return isAuthenticated && !pending;
}

/** Whether the answers kept in this browser have been read. */
export function useStoreHydrated() {
  return useSyncExternalStore(
    callback => useAtlasStore.persist.onFinishHydration(callback),
    () => useAtlasStore.persist.hasHydrated(),
    () => false,
  );
}

export function useComparisonSource() {
  const answers = useAtlasStore(s => s.answers);
  const conditionerAnswers = useAtlasStore(s => s.conditionerAnswers);
  const remote = useAnswersAreRemote();
  const hydrated = useStoreHydrated();
  const source = useMemo(
    () => (remote ? REMOTE_SOURCE : { answers: answersPayload({ answers, conditionerAnswers }) }),
    [answers, conditionerAnswers, remote],
  );
  return { source, remote, hydrated, fingerprint: JSON.stringify([answers, conditionerAnswers, remote]) };
}
