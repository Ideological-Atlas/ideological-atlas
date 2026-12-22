import { useCallback, useState } from 'react';
import { useLocale, useTranslations } from 'next-intl';
import { toast } from 'sonner';
import { ApiError } from '@/lib/client/core/ApiError';
import { AnswersService } from '@/lib/client/services/AnswersService';
import { answersPayload } from '@/hooks/features/useComparisonSource';
import { track } from '@/lib/events';
import { useAtlasStore } from '@/store/useAtlasStore';
import { useAuthStore } from '@/store/useAuthStore';

/** Publish a fixed copy of the current answers and return its identifier. */
export async function createSnapshot() {
  const store = useAtlasStore.getState();
  if (useAuthStore.getState().isAuthenticated) {
    // The API reads the account's answers, so they have to be there first.
    if (!(await store.flushPending())) throw new Error('Answers are not saved yet');
    return (await AnswersService.answersCompletedGenerateCreate()).uuid;
  }
  return (await AnswersService.answersCompletedGenerateCreate(answersPayload(store))).uuid;
}

export function useShareResult() {
  const locale = useLocale();
  const t = useTranslations('Share');
  const [url, setUrl] = useState('');
  const [isOpen, setIsOpen] = useState(false);
  const [isGenerating, setIsGenerating] = useState(false);

  const share = useCallback(async () => {
    setIsGenerating(true);
    try {
      setUrl(`${window.location.origin}/${locale}/answers/${await createSnapshot()}`);
      setIsOpen(true);
      track('result_shared');
    } catch (error) {
      // API errors already show their own message.
      if (!(error instanceof ApiError)) toast.error(t('failed'));
    } finally {
      setIsGenerating(false);
    }
  }, [locale, t]);

  return { url, isOpen, isGenerating, share, close: useCallback(() => setIsOpen(false), []) };
}
