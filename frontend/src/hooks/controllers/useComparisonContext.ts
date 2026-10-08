'use client';

import { useEffect, useState } from 'react';
import { useLocale } from 'next-intl';
import { useAtlasStore } from '@/store/useAtlasStore';
import { useAuthStore } from '@/store/useAuthStore';
import { AnswersService } from '@/lib/client/services/AnswersService';
import { ApiError } from '@/lib/client/core/ApiError';
import { TypeEnum } from '@/lib/client/models/TypeEnum';
import {
  checkVisibility,
  computeVirtualConditionerAnswers,
  mergeConditionerAnswers,
} from '@/lib/domain/atlas-visibility';

export function useComparisonContext(level?: string | null) {
  const locale = useLocale();
  const store = useAtlasStore();
  const remote = useAuthStore(s => s.isAuthenticated && Boolean(s.user?.is_verified));
  const [error, setError] = useState(false);
  const [saving, setSaving] = useState(false);
  const fetch = store.fetchAllData;
  useEffect(() => {
    void fetch(remote, remote);
  }, [fetch, locale, remote]);
  const all = Object.values(store.conditioners).flat();
  const virtual = computeVirtualConditionerAnswers(store.answers, all);
  const combined = mergeConditionerAnswers(store.conditionerAnswers, virtual);
  const conditioners = (store.conditioners[level ?? ''] ?? []).filter(
    item => item.type !== TypeEnum.AXIS_RANGE && checkVisibility(item.condition_rules, combined),
  );
  const save = async (uuid: string, value: string | null) => {
    if (saving) return;
    setError(false);
    setSaving(true);
    try {
      if (remote) {
        if (value !== null) await AnswersService.answersConditionerCreate(uuid, { answer: value });
        else {
          try {
            await AnswersService.answersConditionerDeleteDestroy(uuid);
          } catch (failure) {
            if (!(failure instanceof ApiError && failure.status === 404)) throw failure;
          }
        }
      }
      useAtlasStore.setState(current => {
        const conditionerAnswers = { ...current.conditionerAnswers };
        if (value === null) delete conditionerAnswers[uuid];
        else conditionerAnswers[uuid] = value;
        return { conditionerAnswers, tempCompletedAnswerUuid: null };
      });
    } catch {
      setError(true);
    } finally {
      setSaving(false);
    }
  };
  return {
    conditioners,
    answers: store.conditionerAnswers,
    error,
    saving,
    structureError: store.structureError,
    retry: () => fetch(remote, remote),
    dependencyNames: Object.fromEntries(all.map(item => [item.uuid, item.name])),
    save: (uuid: string, value: string) => {
      void save(uuid, value);
    },
    remove: (uuid: string) => {
      void save(uuid, null);
    },
  };
}
