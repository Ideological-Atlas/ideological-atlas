import { useEffect, useMemo, useState } from 'react';
import { useLocale } from 'next-intl';
import { useAuthStore } from '@/store/useAuthStore';
import { useAtlasStore } from '@/store/useAtlasStore';
import { loadAffinityBatches, type AffinityScores } from '@/lib/affinity-batches';
import { requestScope } from '@/lib/catalog';

export function useAffinityScores(ids: string[]) {
  const locale = useLocale();
  const user = useAuthStore(s => s.user);
  const isAuthenticated = useAuthStore(s => s.isAuthenticated);
  const answers = useAtlasStore(s => s.answers);
  const conditioners = useAtlasStore(s => s.conditionerAnswers);
  const version = useAtlasStore(s => s.contentVersion);
  const [result, setResult] = useState<{ key: string; scores: AffinityScores; completed: number; done: boolean }>();
  const remote = isAuthenticated && Boolean(user?.is_verified);
  const enabled = remote || Object.keys(answers).length > 0 || Object.keys(conditioners).length > 0;
  const source = useMemo(
    () =>
      remote
        ? {}
        : {
            answers: {
              axis: Object.entries(answers).map(([uuid, data]) => ({
                uuid,
                value: data.value,
                margin_left: data.margin_left ?? 0,
                margin_right: data.margin_right ?? 0,
                is_indifferent: data.is_indifferent ?? false,
              })),
              conditioners: Object.entries(conditioners).map(([uuid, value]) => ({ uuid, value })),
            },
          },
    [remote, answers, conditioners],
  );
  // Include the local revision even for server-backed answers, which change after every edit.
  const scope = `${requestScope(locale)}:${version}:${JSON.stringify([answers, conditioners])}`;
  const idKey = JSON.stringify(ids);

  const key = `${scope}:${idKey}`;
  useEffect(() => {
    if (!enabled || ids.length === 0) return;
    const controller = new AbortController();
    loadAffinityBatches(ids, source, scope, controller.signal, (scores, completed) => {
      setResult({ key, scores, completed, done: completed === ids.length });
    });
    return () => controller.abort();
    // idKey compares list contents, so re-rendering a parent does not restart requests.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [idKey, enabled, source, scope, key]);

  const current = result?.key === key && enabled ? result : undefined;
  return {
    scores: current?.scores ?? {},
    isCalculating: enabled && ids.length > 0 && !current?.done,
    enabled,
    progress: ids.length ? Math.round(((current?.completed ?? 0) / ids.length) * 100) : 100,
  };
}
