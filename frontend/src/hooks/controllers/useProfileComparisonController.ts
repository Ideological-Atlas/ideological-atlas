'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import { useLocale } from 'next-intl';
import { ConnectedService } from '@/lib/client/services/ConnectedService';
import { AnswersService } from '@/lib/client/services/AnswersService';
import type { ProfileComparisonResponse } from '@/lib/client/models/ProfileComparisonResponse';
import { useComparisonSource } from './useDiscoveryController';
import { useAtlasStore, type AnswerData, type AnswerUpdatePayload } from '@/store/useAtlasStore';
import { useAuthStore } from '@/store/useAuthStore';
import { ApiError } from '@/lib/client/core/ApiError';
import { requestScope } from '@/lib/catalog';

export function useProfileComparisonController(uuid: string, level?: string) {
  const locale = useLocale();
  const { source, hydrated, fingerprint } = useComparisonSource();
  const remote = useAuthStore(s => s.isAuthenticated && Boolean(s.user?.is_verified));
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
      const previous = state?.data?.comparison_rows.find(row => row.axis_uuid === axisUuid)?.my_answer;
      const answer: AnswerData | null =
        payload === null
          ? null
          : payload.is_indifferent
            ? { value: null, margin_left: null, margin_right: null, is_indifferent: true }
            : {
                value: payload.value ?? previous?.value ?? 0,
                margin_left: payload.margin_left ?? previous?.margin_left ?? 25,
                margin_right: payload.margin_right ?? previous?.margin_right ?? 25,
                is_indifferent: false,
              };
      try {
        if (remote) {
          if (answer) await AnswersService.answersAxisCreate(axisUuid, answer);
          else {
            try {
              await AnswersService.answersAxisDeleteDestroy(axisUuid);
            } catch (error) {
              if (!(error instanceof ApiError && error.status === 404)) throw error;
            }
          }
        }
        // Editing this question never deletes hidden answers or writes an editorial profile.
        useAtlasStore.setState(current => {
          const answers = { ...current.answers };
          if (answer) answers[axisUuid] = answer;
          else delete answers[axisUuid];
          return { answers, tempCompletedAnswerUuid: null };
        });
        setAttempt(value => value + 1);
      } catch {
        setSaveError(true);
        setAttempt(value => value + 1);
      } finally {
        setSaving(false);
      }
    },
    [remote, saving, state?.data],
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
