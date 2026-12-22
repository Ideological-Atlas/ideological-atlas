'use client';

import { useEffect, useState } from 'react';
import { useLocale, useTranslations } from 'next-intl';
import { LoadError } from '@/components/molecules/LoadError';
import type { EntityDetail } from '@/lib/client/models/EntityDetail';
import { ConnectedService } from '@/lib/client/services/ConnectedService';
import { EntityArticle } from './EntityArticle';

/** Loads an entity in the browser, for the quick view. Its page is rendered on the server. */
export function EntityContent({ uuid }: { uuid: string }) {
  const locale = useLocale();
  const t = useTranslations('Connected');
  const [attempt, setAttempt] = useState(0);
  const [state, setState] = useState<{ uuid: string; data?: EntityDetail; error?: boolean }>();
  useEffect(() => {
    let active = true;
    const request = ConnectedService.entityDetail({ uuid });
    request
      .then(data => {
        if (active) setState({ uuid, data });
      })
      .catch(() => {
        if (active) setState({ uuid, error: true });
      });
    return () => {
      active = false;
      request.cancel();
    };
  }, [uuid, locale, attempt]);
  if (state?.uuid === uuid && state.error) return <LoadError onRetry={() => setAttempt(a => a + 1)} />;
  const data = state?.uuid === uuid ? state.data : undefined;
  if (data) return <EntityArticle data={data} quick />;
  return (
    <div role="status" className="space-y-6">
      <span className="sr-only">{t('loading')}</span>
      <div className="bg-muted h-56 animate-pulse rounded-xl" />
      <div className="bg-muted h-9 w-2/3 animate-pulse rounded-lg" />
      <div className="bg-muted h-20 animate-pulse rounded-xl" />
      <div className="bg-muted h-40 animate-pulse rounded-xl" />
    </div>
  );
}
