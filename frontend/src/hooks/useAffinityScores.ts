import { useEffect, useState } from 'react';
import { useLocale } from 'next-intl';
import { useAuthStore } from '@/store/useAuthStore';
import { useAtlasStore } from '@/store/useAtlasStore';
import { loadAffinityBatches, type AffinityScores } from '@/lib/affinity-batches';
import { requestScope } from '@/lib/catalog';
import { useComparisonSource } from '@/hooks/features/useComparisonSource';

export function useAffinityScores(ids: string[]) {
  const locale = useLocale();
  const { source } = useComparisonSource();
  const isAuthenticated = useAuthStore(s => s.isAuthenticated);
  const answers = useAtlasStore(s => s.answers);
  const conditioners = useAtlasStore(s => s.conditionerAnswers);
  const version = useAtlasStore(s => s.contentVersion);
  const [result, setResult] = useState<{ key: string; scores: AffinityScores; completed: number; done: boolean }>();
  const enabled = isAuthenticated || Object.keys(answers).length > 0 || Object.keys(conditioners).length > 0;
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
