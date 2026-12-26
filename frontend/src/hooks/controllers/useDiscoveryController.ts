'use client';

import { useCallback, useEffect, useMemo, useState } from 'react';
import { useLocale } from 'next-intl';
import { useAuthStore } from '@/store/useAuthStore';
import { useAtlasStore } from '@/store/useAtlasStore';
import { requestScope } from '@/lib/catalog';
import { PerformanceService } from '@/lib/performance-client/services/PerformanceService';
import type { DiscoveryAffinityResponse } from '@/lib/performance-client/models/DiscoveryAffinityResponse';
import { useConfetti } from '@/hooks/useConfetti';
import { useComparisonSource } from '@/hooks/features/useComparisonSource';
import { hasEnoughAnswers, isNumericAnswer } from '@/lib/domain/comparison-minimum';

export const DISCOVERY_CATEGORIES = [
  'pensamiento',
  'movimiento',
  'organizacion',
  'figura',
  'opinion',
  'regimen',
] as const;
export type DiscoveryCategory = (typeof DISCOVERY_CATEGORIES)[number];

interface DiscoveryOptions {
  /** Level compared first; the API picks the deepest answered one by default. */
  level?: string;
  /** Skips the check against the questionnaire, which then does not have to be loaded. */
  ready?: boolean;
}

export function useDiscoveryController({ level: initialLevel, ready }: DiscoveryOptions = {}) {
  const locale = useLocale();
  const { source, hydrated, fingerprint } = useComparisonSource();
  const answers = useAtlasStore(s => s.answers);
  const isAuthenticated = useAuthStore(s => s.isAuthenticated);
  const fetchAllData = useAtlasStore(s => s.fetchAllData);
  const structureError = useAtlasStore(s => s.structureError);
  const known = useAtlasStore(s => s.isInitialized && (!isAuthenticated || s.isAnswersInitialized || s.answersError));
  const enoughInStructure = useAtlasStore(hasEnoughAnswers);
  const [level, setLevel] = useState<string | undefined>(initialLevel);
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState<{ key: string; data?: DiscoveryAffinityResponse; error?: boolean }>();
  const [celebration, setCelebration] = useState<{ key: string; colors: string[]; animated: boolean }>();
  const { triggerConfetti } = useConfetti();
  const key = JSON.stringify([requestScope(locale), fingerprint, level, attempt]);
  useEffect(() => {
    if (ready === undefined) void fetchAllData();
  }, [ready, fetchAllData, isAuthenticated, locale]);
  // Undefined until the answers and the questionnaire are known.
  const enough =
    ready ?? (structureError ? Object.values(answers).some(isNumericAnswer) : known ? enoughInStructure : undefined);
  useEffect(() => {
    if (!hydrated || !enough) return;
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
  }, [hydrated, enough, key, source, level, fingerprint, triggerConfetti]);
  const current = result?.key === key ? result : undefined;
  const data = current?.data;
  const answered = useMemo(() => Object.values(answers).filter(isNumericAnswer).length, [answers]);
  const retry = useCallback(() => setAttempt(value => value + 1), []);
  return {
    data,
    empty: hydrated && enough === false,
    waiting: !hydrated || enough === undefined,
    loading: !current,
    error: Boolean(current?.error),
    retry,
    setLevel,
    answered,
    celebration: data && celebration?.key === key ? celebration : undefined,
  };
}
