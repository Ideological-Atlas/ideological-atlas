'use client';

import { useCallback, useEffect, useMemo, useState, useSyncExternalStore } from 'react';
import { useLocale } from 'next-intl';
import { useAuthStore } from '@/store/useAuthStore';
import { useAtlasStore } from '@/store/useAtlasStore';
import { requestScope } from '@/lib/catalog';
import { PerformanceService } from '@/lib/performance-client/services/PerformanceService';
import type { DiscoveryAffinityResponse } from '@/lib/performance-client/models/DiscoveryAffinityResponse';
import { useConfetti } from '@/hooks/useConfetti';

export const DISCOVERY_CATEGORIES = ['pensamiento', 'movimiento', 'organizacion', 'figura', 'regimen'] as const;
export type DiscoveryCategory = (typeof DISCOVERY_CATEGORIES)[number];

const REMOTE_SOURCE = {};

export function useComparisonSource() {
  const answers = useAtlasStore(s => s.answers);
  const conditioners = useAtlasStore(s => s.conditionerAnswers);
  const remote = useAuthStore(s => s.isAuthenticated && Boolean(s.user?.is_verified));
  const hydrated = useSyncExternalStore(
    callback => useAtlasStore.persist.onFinishHydration(callback),
    () => useAtlasStore.persist.hasHydrated(),
    () => false,
  );
  const source = useMemo(
    () =>
      remote
        ? REMOTE_SOURCE
        : {
            answers: {
              axis: Object.entries(answers).map(([uuid, answer]) => ({
                uuid,
                ...answer,
                margin_left: answer.margin_left ?? 0,
                margin_right: answer.margin_right ?? 0,
                is_indifferent: answer.is_indifferent ?? false,
              })),
              conditioners: Object.entries(conditioners).map(([uuid, value]) => ({ uuid, value })),
            },
          },
    [answers, conditioners, remote],
  );
  return { source, hydrated, fingerprint: JSON.stringify([answers, conditioners, remote]) };
}

export function useDiscoveryController() {
  const locale = useLocale();
  const { source, hydrated, fingerprint } = useComparisonSource();
  const answers = useAtlasStore(s => s.answers);
  const [level, setLevel] = useState<string>();
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState<{ key: string; data?: DiscoveryAffinityResponse; error?: boolean }>();
  const [celebration, setCelebration] = useState<{ key: string; colors: string[]; animated: boolean }>();
  const { triggerConfetti } = useConfetti();
  const key = JSON.stringify([requestScope(locale), fingerprint, level, attempt]);
  useEffect(() => {
    if (!hydrated) return;
    let active = true;
    const request = PerformanceService.discoveryAffinities({ requestBody: { ...source, complexity_uuid: level } });
    request
      .then(data => {
        if (!active) return;
        setResult({ key, data });
        // Celebrate the new comparison as soon as its winners are known. The burst runs
        // once per answer set and session; the result view always announces completion.
        const winners = DISCOVERY_CATEGORIES.flatMap(category =>
          (data.categories[category] ?? []).filter(row => row.rank === 1).map(row => row.entity.color ?? '#64748b'),
        );
        if (!winners.length) {
          setCelebration(undefined);
          return;
        }
        const completion = JSON.stringify([useAuthStore.getState().user?.uuid ?? 'anonymous', fingerprint]);
        let animated = false;
        try {
          if (sessionStorage.getItem('atlas-discovery-celebrated') !== completion) {
            animated = triggerConfetti(winners);
            if (animated) sessionStorage.setItem('atlas-discovery-celebrated', completion);
          }
        } catch {
          // Storage can be disabled; the burst may still run and the result stays usable.
          animated = triggerConfetti(winners);
        }
        setCelebration({ key, colors: winners, animated });
      })
      .catch(() => {
        if (active) setResult({ key, error: true });
      });
    return () => {
      active = false;
      request.cancel();
    };
  }, [hydrated, key, source, level, fingerprint, triggerConfetti]);
  const current = result?.key === key ? result : undefined;
  const data = current?.data;
  const answered = useMemo(
    () => Object.values(answers).filter(answer => typeof answer?.value === 'number').length,
    [answers],
  );
  const retry = useCallback(() => setAttempt(value => value + 1), []);
  return {
    data,
    loading: !current,
    error: Boolean(current?.error),
    retry,
    setLevel,
    answered,
    celebration: data && celebration?.key === key ? celebration : undefined,
  };
}
