'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import { useLocale } from 'next-intl';
import { ConnectedService } from '@/lib/client/services/ConnectedService';
import type { ProfileComparisonResponse } from '@/lib/client/models/ProfileComparisonResponse';
import { useComparisonSource } from '@/hooks/features/useComparisonSource';
import { useAtlasStore, type AnswerUpdatePayload } from '@/store/useAtlasStore';
import { requestScope } from '@/lib/catalog';

export function useProfileComparisonController(uuid: string, level?: string) {
  const locale = useLocale();
  const { source, remote, hydrated, fingerprint } = useComparisonSource();
  const [attempt, setAttempt] = useState(0);
  const [saveError, setSaveError] = useState(false);
  const [saving, setSaving] = useState(false);
  const initialLevel = useRef<{ uuid: string; level?: string }>({ uuid });
  const [state, setState] = useState<{
    scope: string;
    key: string;
    data?: ProfileComparisonResponse;
    error?: boolean;
  }>();
  const scope = JSON.stringify([uuid, requestScope(locale), remote]);
  const key = JSON.stringify([scope, level, fingerprint, attempt]);
  useEffect(() => {
    if (!hydrated) return;
    let active = true;
    const retainedLevel = initialLevel.current.uuid === uuid ? initialLevel.current.level : undefined;
    const request = ConnectedService.profileComparison({
      uuid,
      requestBody: { ...source, complexity_uuid: level ?? retainedLevel },
    });
    request
      .then(data => {
        if (!active) return;
        initialLevel.current = { uuid, level: data.complexity_uuid ?? undefined };
        setState({ scope, key, data });
      })
      .catch(() => {
        if (active)
          setState(previous => ({
            scope,
            key,
            error: true,
            data: previous?.scope === scope ? previous.data : undefined,
          }));
      });
    return () => {
      active = false;
      request.cancel();
    };
  }, [uuid, level, locale, hydrated, source, scope, key]);

  const save = useCallback(
    async (axisUuid: string, payload: AnswerUpdatePayload | null) => {
      if (saving) return;
      setSaveError(false);
      setSaving(true);
      const base = state?.data?.comparison_rows.find(row => row.axis_uuid === axisUuid)?.my_answer;
      const store = useAtlasStore.getState();
      // Editing this question never deletes hidden answers or writes an editorial profile.
      const saved = await (payload === null
        ? store.deleteAnswer(axisUuid, { cleanup: false })
        : store.saveAnswer(axisUuid, payload, { cleanup: false, base }));
      setSaveError(!saved);
      setAttempt(value => value + 1);
      setSaving(false);
    },
    [saving, state?.data],
  );
  return {
    data: state?.scope === scope ? state.data : undefined,
    error: state?.key === key && state.error,
    refreshing: state?.key !== key,
    retry: () => setAttempt(value => value + 1),
    saveAnswer: (axis: string, payload: AnswerUpdatePayload) => {
      void save(axis, payload);
    },
    deleteAnswer: (axis: string) => {
      void save(axis, null);
    },
    saving,
    saveError,
    attempt,
  };
}
