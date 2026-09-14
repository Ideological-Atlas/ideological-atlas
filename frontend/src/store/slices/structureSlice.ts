import { useAuthStore } from '@/store/useAuthStore';
import { refreshAuthTokenClean } from '@/lib/client/auth/clean-actions';
import type { StateCreator } from 'zustand';
import type { AtlasStore, StructureSlice } from '@/types/atlas';
import { PerformanceService } from '@/lib/performance-client/services/PerformanceService';
import { cachedRead, READ_CACHE_MS } from '@/lib/read-cache';
import { requestScope } from '@/lib/catalog';
import { getApiLocale } from '@/lib/api-config';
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
        contentVersion: '',
        structureError: null,
      });
    },

    fetchAllData: () => {
      // Hydration can update the session before a controller's first effect runs.
      const auth = useAuthStore.getState();
      const scope = requestScope(getApiLocale());
      const shouldFetchAnswers = auth.isAuthenticated && Boolean(auth.user?.is_verified);
      if (pending?.scope === scope) return pending.promise;
      if (
        loadedScope === scope &&
        get().isInitialized &&
        Date.now() - loadedAt < READ_CACHE_MS &&
        (!shouldFetchAnswers || get().isAnswersInitialized)
      )
        return Promise.resolve();
      const currentGeneration = ++generation;
      const initialAnswers = get().answers;
      const initialConditioners = get().conditionerAnswers;
      set({ structureError: null });
      const promise = (async () => {
        try {
          if (auth.isAuthenticated && !auth.accessToken) {
            const restored = await refreshAuthTokenClean();
            if (!restored.success) throw new Error('Session expired');
          }
          const [bootstrap, personal] = await Promise.all([
            cachedRead(`${scope}:structure`, async () => {
              const fetchedAt = Date.now();
              return { data: await PerformanceService.structureBootstrap(), fetchedAt };
            }),
            shouldFetchAnswers ? PerformanceService.personalAnswers() : Promise.resolve(null),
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
            (personal?.axis ?? []).map(item => [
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
            (personal?.conditioners ?? []).map(item => [item.conditioner_uuid, item.answer]),
          );
          loadedScope = scope;
          loadedAt = bootstrap.fetchedAt;
          set(state => ({
            complexities: data.complexities,
            sections,
            axes,
            conditioners,
            contentVersion: data.version,
            isInitialized: true,
            isAnswersInitialized: Boolean(personal),
            ...(personal
              ? {
                  answers: mergePending(initialAnswers, state.answers, remoteAnswers),
                  conditionerAnswers: mergePending(initialConditioners, state.conditionerAnswers, remoteConditioners),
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
