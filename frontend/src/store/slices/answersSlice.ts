import type { StateCreator } from 'zustand';
import type { AtlasStore, AnswersSlice, AnswerData } from '@/types/atlas';
import { calculateGlobalCleanup } from '@/lib/domain/atlas-logic';
import { DEFAULT_MARGIN } from '@/lib/domain/answer-defaults';

export function resolveAnswer(payload: Partial<AnswerData>, current: AnswerData | null | undefined): AnswerData {
  if (payload.is_indifferent) return { value: null, margin_left: null, margin_right: null, is_indifferent: true };
  return {
    value: payload.value ?? current?.value ?? 0,
    margin_left: payload.margin_left ?? current?.margin_left ?? DEFAULT_MARGIN,
    margin_right: payload.margin_right ?? current?.margin_right ?? DEFAULT_MARGIN,
    is_indifferent: false,
  };
}

const deletions = (uuids: string[]) => Object.fromEntries(uuids.map(uuid => [uuid, 'delete' as const]));

export const createAnswersSlice: StateCreator<AtlasStore, [], [], AnswersSlice> = (set, get) => {
  /** Apply an edit, drop the answers it hides and send everything to the account, if there is one. */
  const commit = (
    answers: Record<string, AnswerData>,
    conditionerAnswers: Record<string, string>,
    edited: Parameters<AtlasStore['markPending']>[0],
    cleanup = true,
  ) => {
    const { conditioners, sections, axes } = get();
    const result = cleanup
      ? calculateGlobalCleanup(
          answers,
          conditionerAnswers,
          Object.values(conditioners).flat(),
          Object.values(sections).flat(),
          axes,
        )
      : {
          nextAxisAnswers: answers,
          nextCondAnswers: conditionerAnswers,
          axesToRemoveRemote: [],
          condsToRemoveRemote: [],
        };
    set({
      answers: result.nextAxisAnswers,
      conditionerAnswers: result.nextCondAnswers,
      tempCompletedAnswerUuid: null,
    });
    get().markPending({
      axis: { ...edited.axis, ...deletions(result.axesToRemoveRemote) },
      conditioners: { ...edited.conditioners, ...deletions(result.condsToRemoveRemote) },
    });
    return get().flushPending();
  };

  return {
    answers: {},
    conditionerAnswers: {},
    tempCompletedAnswerUuid: null,

    setTempCompletedAnswerUuid: uuid => set({ tempCompletedAnswerUuid: uuid }),

    saveAnswer: (axisUuid, payload, options) => {
      const { answers, conditionerAnswers } = get();
      const next = { ...answers, [axisUuid]: resolveAnswer(payload, options?.base ?? answers[axisUuid]) };
      return commit(next, conditionerAnswers, { axis: { [axisUuid]: 'save' } }, options?.cleanup);
    },

    deleteAnswer: (axisUuid, options) => {
      const { answers, conditionerAnswers } = get();
      const next = { ...answers };
      delete next[axisUuid];
      return commit(next, conditionerAnswers, { axis: { [axisUuid]: 'delete' } }, options?.cleanup);
    },

    saveConditionerAnswer: (uuid, value, options) => {
      // The API stores no empty answers: clearing a text field removes the answer.
      if (!value) return get().deleteConditionerAnswer(uuid, options);
      const { answers, conditionerAnswers } = get();
      const next = { ...conditionerAnswers, [uuid]: value };
      return commit(answers, next, { conditioners: { [uuid]: 'save' } }, options?.cleanup);
    },

    deleteConditionerAnswer: (uuid, options) => {
      const { answers, conditionerAnswers } = get();
      const next = { ...conditionerAnswers };
      delete next[uuid];
      return commit(answers, next, { conditioners: { [uuid]: 'delete' } }, options?.cleanup);
    },
  };
};
