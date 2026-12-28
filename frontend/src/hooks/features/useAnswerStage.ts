import { useStoreHydrated } from '@/hooks/features/useComparisonSource';
import { answerStage, type AnswerStage } from '@/lib/domain/answer-stage';
import { useAtlasStore } from '@/store/useAtlasStore';

export function useAnswerStage(): AnswerStage {
  const hydrated = useStoreHydrated();
  const stage = useAtlasStore(s => answerStage(s.answers));
  return hydrated ? stage : 'none';
}
