import { useCallback, useEffect, useMemo, useState } from 'react';
import { useLocale } from 'next-intl';
import { requestScope } from '@/lib/catalog';
import { QuickTestService, type QuickTest } from '@/lib/client/services/QuickTestService';
import { fitMargins } from '@/lib/domain/answer-defaults';
import { track, trackOnce } from '@/lib/events';
import { cachedRead } from '@/lib/read-cache';
import { useAtlasStore } from '@/store/useAtlasStore';
import { useAuthStore } from '@/store/useAuthStore';
import { useStoreHydrated } from '@/hooks/features/useComparisonSource';

/** Positions offered by the short test on the -100..100 scale of the atlas. */
export const QUICK_VALUES = [-80, -40, 0, 40, 80] as const;

const isAnswered = (answer?: { value: number | null; is_indifferent?: boolean }) =>
  Boolean(answer && (answer.value !== null || answer.is_indifferent));

export function useQuickTest() {
  const locale = useLocale();
  const hydrated = useStoreHydrated();
  const isAuthenticated = useAuthStore(s => s.isAuthenticated);
  const answersKnown = useAtlasStore(s => !isAuthenticated || s.isAnswersInitialized || s.answersError);
  const answers = useAtlasStore(s => s.answers);
  const { saveAnswer, deleteAnswer, fetchAllData } = useAtlasStore.getState();

  const [attempt, setAttempt] = useState(0);
  const [loaded, setLoaded] = useState<{ locale: string; test?: QuickTest; error?: boolean }>();
  const [position, setPosition] = useState<number>();
  const [finished, setFinished] = useState<boolean>();

  useEffect(() => {
    let active = true;
    cachedRead(`${requestScope(locale)}:quick-test`, () => QuickTestService.retrieve())
      .then(test => active && setLoaded({ locale, test }))
      .catch(() => active && setLoaded({ locale, error: true }));
    return () => {
      active = false;
    };
  }, [locale, attempt]);

  useEffect(() => {
    // An account's own answers decide where the test starts, and are never overwritten by accident.
    if (isAuthenticated) void fetchAllData();
  }, [isAuthenticated, fetchAllData]);

  const current = loaded?.locale === locale ? loaded : undefined;
  const axes = useMemo(() => current?.test?.axes ?? [], [current]);
  const ready = hydrated && answersKnown && axes.length > 0;
  const pending = axes.findIndex(axis => !isAnswered(answers[axis.uuid]));
  const answered = axes.filter(axis => isAnswered(answers[axis.uuid])).length;

  // Resume where it was left. Fixed on arrival: answering must not move the question by itself.
  if (ready && position === undefined) {
    setPosition(Math.max(pending, 0));
    setFinished(pending === -1);
  }

  const index = position ?? 0;
  const axis = axes[index];

  const go = useCallback((next: number) => {
    setFinished(false);
    setPosition(next);
  }, []);
  const next = () => {
    if (index < axes.length - 1) go(index + 1);
    else {
      setFinished(true);
      track('quick_test_completed');
    }
  };

  return {
    error: Boolean(current?.error),
    ready,
    test: current?.test,
    axes,
    axis,
    index,
    answered,
    finished: Boolean(finished),
    answer: axis ? answers[axis.uuid] : undefined,
    retry: () => {
      setLoaded(undefined);
      setAttempt(value => value + 1);
    },
    next,
    previous: () => go(Math.max(0, index - 1)),
    restart: () => go(0),
    choose: (value: (typeof QUICK_VALUES)[number] | 'indifferent') => {
      if (!axis) return;
      trackOnce('test_started');
      void saveAnswer(
        axis.uuid,
        value === 'indifferent' ? { is_indifferent: true } : { value, ...fitMargins(value), is_indifferent: false },
        { cleanup: false },
      );
    },
    clear: () => {
      if (axis) void deleteAnswer(axis.uuid, { cleanup: false });
    },
  };
}
