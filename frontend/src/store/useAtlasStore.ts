import { create } from 'zustand';
import { persist, createJSONStorage } from 'zustand/middleware';
import type { AtlasStore } from '@/types/atlas';
import { createStructureSlice } from './slices/structureSlice';
import { createAnswersSlice } from './slices/answersSlice';
import { createSyncSlice } from './slices/syncSlice';

export type { AnswerData, AnswerUpdatePayload } from '@/types/atlas';

export const useAtlasStore = create<AtlasStore>()(
  persist(
    (...a) => ({
      ...createStructureSlice(...a),
      ...createAnswersSlice(...a),
      ...createSyncSlice(...a),
      reset: () => a[1]().resetStructure(),
    }),
    {
      name: 'atlas-storage',
      storage: typeof window === 'undefined' ? undefined : createJSONStorage(() => window.localStorage),
      partialize: state => ({
        answers: state.answers,
        conditionerAnswers: state.conditionerAnswers,
        tempCompletedAnswerUuid: state.tempCompletedAnswerUuid,
        pending: state.pending,
        answersOwner: state.answersOwner,
      }),
    },
  ),
);
