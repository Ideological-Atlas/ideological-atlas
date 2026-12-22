'use client';

import { useCallback, useEffect } from 'react';
import { useLocale } from 'next-intl';
import { useRouter } from 'next/navigation';
import { refreshAuthTokenAction } from '@/actions/auth';
import { AtlasSkeleton } from '@/components/molecules/AtlasSkeleton';
import { LoadError } from '@/components/molecules/LoadError';

/** A page cannot renew the session while it renders, so the browser asks for it and tries again. */
export function AdminSession({ state }: { state: 'expired' | 'unavailable' }) {
  const locale = useLocale();
  const router = useRouter();

  const renew = useCallback(async () => {
    const result = await refreshAuthTokenAction().catch(() => undefined);
    if (result && !result.success && result.reason === 'unauthorized') router.replace(`/${locale}/login`);
    else router.refresh();
  }, [locale, router]);

  useEffect(() => {
    if (state === 'expired') void renew();
  }, [state, renew]);

  return state === 'expired' ? <AtlasSkeleton /> : <LoadError onRetry={() => router.refresh()} />;
}
