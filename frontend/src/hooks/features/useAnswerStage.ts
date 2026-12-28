import { useEffect } from 'react';
import { useStoreHydrated } from '@/hooks/features/useComparisonSource';
import { answerStage, isAnswerStageUncertain, type AnswerStage } from '@/lib/domain/answer-stage';
import { useAtlasStore } from '@/store/useAtlasStore';
import { useAuthStore } from '@/store/useAuthStore';

export function useAnswerStage(): AnswerStage {
  const hydrated = useStoreHydrated();
  const isAuthenticated = useAuthStore(s => s.isAuthenticated);
  const stage = useAtlasStore(answerStage);
  const uncertain = useAtlasStore(s => isAnswerStageUncertain(s, isAuthenticated));
  const fetchAllData = useAtlasStore(s => s.fetchAllData);
  useEffect(() => {
    if (hydrated && uncertain) void fetchAllData();
  }, [hydrated, uncertain, isAuthenticated, fetchAllData]);
  return hydrated ? stage : 'none';
}
