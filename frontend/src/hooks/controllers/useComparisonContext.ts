'use client';

import { useEffect, useState } from 'react';
import { useLocale } from 'next-intl';
import { useAtlasStore } from '@/store/useAtlasStore';
import { useAuthStore } from '@/store/useAuthStore';
import { TypeEnum } from '@/lib/client/models/TypeEnum';
import {
  checkVisibility,
  computeVirtualConditionerAnswers,
  mergeConditionerAnswers,
} from '@/lib/domain/atlas-visibility';

export function useComparisonContext(level?: string | null) {
  const locale = useLocale();
  const store = useAtlasStore();
  const isAuthenticated = useAuthStore(s => s.isAuthenticated);
  const [error, setError] = useState(false);
  const [saving, setSaving] = useState(false);
  const fetch = store.fetchAllData;
  useEffect(() => {
    void fetch();
  }, [fetch, locale, isAuthenticated]);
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
    // Answering a context question here never deletes answers it would hide in the atlas.
    const saved = await (value === null
      ? store.deleteConditionerAnswer(uuid, { cleanup: false })
      : store.saveConditionerAnswer(uuid, value, { cleanup: false }));
    setError(!saved);
    setSaving(false);
  };
  return {
    conditioners,
    answers: store.conditionerAnswers,
    error,
    saving,
    structureError: store.structureError,
    retry: () => fetch(),
    dependencyNames: Object.fromEntries(all.map(item => [item.uuid, item.name])),
    save: (uuid: string, value: string) => {
      void save(uuid, value);
    },
    remove: (uuid: string) => {
      void save(uuid, null);
    },
  };
}
