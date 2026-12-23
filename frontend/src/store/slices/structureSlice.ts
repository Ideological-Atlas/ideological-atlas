import { useAuthStore } from '@/store/useAuthStore';
import { refreshAuthTokenClean } from '@/lib/client/auth/clean-actions';
import { overlayPending } from './syncSlice';
import type { StateCreator } from 'zustand';
import type { AtlasStore, StructureSlice } from '@/types/atlas';
import { PerformanceService } from '@/lib/performance-client/services/PerformanceService';
import { cachedRead, READ_CACHE_MS } from '@/lib/read-cache';
import { requestScope } from '@/lib/catalog';
import { getApiLocale } from '@/lib/api-config';
import { translateConditionerAnswers } from '@/lib/domain/atlas-visibility';
import type { ConditionerModel } from '@/lib/performance-client/models/ConditionerModel';
import type { ConditionerRuleModel } from '@/lib/performance-client/models/ConditionerRuleModel';
import type { IdeologyConditioner } from '@/lib/client/models/IdeologyConditioner';
import type { IdeologySectionConditioner } from '@/lib/client/models/IdeologySectionConditioner';
import type { TypeEnum } from '@/lib/client/models/TypeEnum';

function normalizeConditioner(item: ConditionerModel): IdeologyConditioner {
  return {
    ...item,
    type: item.type as TypeEnum,
    source_axis_uuid: item.source_axis_uuid ?? null,
    condition_rules: normalizeRules(item.condition_rules),
  };
}

function normalizeRules(rules?: ConditionerRuleModel[]): IdeologySectionConditioner[] {
  return (rules ?? []).flatMap(rule =>
    rule.conditioner ? [{ ...rule, conditioner: normalizeConditioner(rule.conditioner) }] : [],
  );
}

function mergePending<T>(initial: Record<string, T>, current: Record<string, T>, remote: Record<string, T>) {
  const merged = { ...remote };
  for (const key of new Set([...Object.keys(initial), ...Object.keys(current)])) {
    if (initial[key] === current[key]) continue;
    if (key in current) merged[key] = current[key];
    else delete merged[key];
  }
  return merged;
}

export const createStructureSlice: StateCreator<AtlasStore, [], [], StructureSlice> = (set, get) => {
  let pending: { scope: string; promise: Promise<void> } | undefined;
  let generation = 0;
  let loadedScope = '';
  let loadedAt = 0;
  return {
    complexities: [],
    conditioners: {},
    sections: {},
    axes: {},
    isInitialized: false,
    isAnswersInitialized: false,
    answersError: false,
    contentVersion: '',
    structureError: null,

    resetStructure: () => {
      generation++;
      pending = undefined;
      loadedScope = '';
      loadedAt = 0;
      set({
        complexities: [],
        conditioners: {},
        sections: {},
        axes: {},
        isInitialized: false,
        isAnswersInitialized: false,
        answersError: false,
        contentVersion: '',
        structureError: null,
      });
    },

    fetchAllData: () => {
      // Hydration can update the session before a controller's first effect runs.
      const auth = useAuthStore.getState();
      const scope = requestScope(getApiLocale());
      const account = auth.isAuthenticated ? auth.user?.uuid : undefined;
      if (pending?.scope === scope) return pending.promise;
      if (
        loadedScope === scope &&
        get().isInitialized &&
        Date.now() - loadedAt < READ_CACHE_MS &&
        (!account || get().isAnswersInitialized)
      )
        return Promise.resolve();
      const currentGeneration = ++generation;
      set({ structureError: null, answersError: false });

      const loadStructure = () =>
        cachedRead(`${scope}:structure`, async () => {
          const fetchedAt = Date.now();
          return { data: await PerformanceService.structureBootstrap(), fetchedAt };
        });
      /** The questionnaire works without the account, so nothing here may stop it from loading. */
      const loadPersonal = async (userUuid: string) => {
        get().adoptAnswers(userUuid);
        await get().flushPending();
        const initial = { answers: get().answers, conditionerAnswers: get().conditionerAnswers };
        try {
          return { initial, data: await PerformanceService.personalAnswers() };
        } catch {
          return null;
        }
      };

      const promise = (async () => {
        try {
          let restored: Awaited<ReturnType<typeof refreshAuthTokenClean>> | undefined;
          if (account && !auth.accessToken) {
            restored = await refreshAuthTokenClean();
            if (!restored.success && restored.reason === 'unauthorized') {
              // The session is over: load again as a guest.
              if (currentGeneration !== generation) return;
              pending = undefined;
              return await get().fetchAllData();
            }
          }
          const [bootstrap, personal] = await Promise.all([
            loadStructure(),
            account && restored?.success !== false ? loadPersonal(account) : null,
          ]);
          if (currentGeneration !== generation || scope !== requestScope(getApiLocale())) return;
          const { data } = bootstrap;
          const sections = Object.fromEntries(
            Object.entries(data.sections).map(([key, items]) => [
              key,
              items.map(item => ({ ...item, condition_rules: normalizeRules(item.condition_rules) })),
            ]),
          );
          const axes = Object.fromEntries(
            Object.entries(data.axes).map(([key, items]) => [
              key,
              items.map(item => ({ ...item, condition_rules: normalizeRules(item.condition_rules) })),
            ]),
          );
          const conditioners = Object.fromEntries(
            Object.entries(data.conditioners).map(([key, items]) => [key, items.map(normalizeConditioner)]),
          );
          const remoteAnswers = Object.fromEntries(
            (personal?.data.axis ?? []).map(item => [
              item.axis_uuid,
              {
                value: item.value ?? null,
                margin_left: item.margin_left,
                margin_right: item.margin_right,
                is_indifferent: item.is_indifferent ?? false,
              },
            ]),
          );
          const remoteConditioners = Object.fromEntries(
            (personal?.data.conditioners ?? []).map(item => [item.conditioner_uuid, item.answer]),
          );
          loadedScope = scope;
          loadedAt = bootstrap.fetchedAt;
          const inThisLanguage = (answers: Record<string, string>) =>
            translateConditionerAnswers(answers, Object.values(conditioners).flat());
          set(state => ({
            complexities: data.complexities,
            sections,
            axes,
            conditioners,
            contentVersion: data.version,
            isInitialized: true,
            isAnswersInitialized: Boolean(personal),
            answersError: Boolean(account) && !personal,
            conditionerAnswers: inThisLanguage(state.conditionerAnswers),
            ...(personal
              ? {
                  answers: overlayPending(
                    mergePending(personal.initial.answers, state.answers, remoteAnswers),
                    state.answers,
                    state.pending.axis,
                  ),
                  conditionerAnswers: inThisLanguage(
                    overlayPending(
                      mergePending(personal.initial.conditionerAnswers, state.conditionerAnswers, remoteConditioners),
                      state.conditionerAnswers,
                      state.pending.conditioners,
                    ),
                  ),
                }
              : {}),
          }));
        } catch (error) {
          if (currentGeneration === generation) {
            set({ structureError: error instanceof Error ? error.message : 'Loading failed' });
          }
        } finally {
          if (currentGeneration === generation) pending = undefined;
        }
      })();
      pending = { scope, promise };
      return promise;
    },

    initializeStructure: data => {
      set({
        complexities: data.complexities,
        conditioners: data.conditioners,
        sections: data.sections,
        axes: data.axes,
        answers: { ...get().answers, ...data.answers },
        conditionerAnswers: { ...get().conditionerAnswers, ...data.conditionerAnswers },
        isInitialized: true,
        isAnswersInitialized: true,
      });
    },
  };
};
