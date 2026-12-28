import { useEffect } from 'react';
import { useLocale } from 'next-intl';
import { useAtlasProgress } from '@/hooks/features/atlas/useAtlasProgress';
import { useAtlasVisibility } from '@/hooks/features/atlas/useAtlasVisibility';
import { isAtlasComplete } from '@/lib/domain/answer-stage';
import { useAtlasStore } from '@/store/useAtlasStore';

export function useAtlasComplete() {
  const locale = useLocale();
  const { checkVisibility } = useAtlasVisibility();
  const { progressMap } = useAtlasProgress({ checkVisibility });
  const isInitialized = useAtlasStore(s => s.isInitialized);
  const fetchAllData = useAtlasStore(s => s.fetchAllData);
  useEffect(() => {
    void fetchAllData();
  }, [fetchAllData, locale]);
  return isInitialized && isAtlasComplete(progressMap);
}
