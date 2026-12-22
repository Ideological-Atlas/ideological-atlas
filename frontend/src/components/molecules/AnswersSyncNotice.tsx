'use client';

import { useEffect, useState } from 'react';
import { useLocale, useTranslations } from 'next-intl';
import { Button } from '@/components/atoms/Button';
import { Link } from '@/components/atoms/SmartLink';
import { useAtlasStore } from '@/store/useAtlasStore';
import { useAuthStore } from '@/store/useAuthStore';
import { cn } from '@/lib/utils';

const RETRY_MS = 30_000;

/** Tells whether answers are still waiting to reach the account, and keeps trying to send them. */
export function AnswersSyncNotice({ className }: { className?: string }) {
  const t = useTranslations('Sync');
  const locale = useLocale();
  const isAuthenticated = useAuthStore(s => s.isAuthenticated);
  const count = useAtlasStore(s => Object.keys(s.pending.axis).length + Object.keys(s.pending.conditioners).length);
  const failed = useAtlasStore(s => s.syncState === 'error');
  const unread = useAtlasStore(s => s.answersError);
  const [retrying, setRetrying] = useState(false);

  const waiting = isAuthenticated && count > 0 && failed;
  useEffect(() => {
    if (!waiting) return;
    const flush = () => void useAtlasStore.getState().flushPending();
    const timer = setInterval(flush, RETRY_MS);
    window.addEventListener('online', flush);
    return () => {
      clearInterval(timer);
      window.removeEventListener('online', flush);
    };
  }, [waiting]);

  const signedOut = !isAuthenticated && count > 0;
  if (!waiting && !signedOut && !(isAuthenticated && unread)) return null;

  const retry = async () => {
    setRetrying(true);
    if (waiting) await useAtlasStore.getState().retryPending();
    if (useAtlasStore.getState().answersError) await useAtlasStore.getState().fetchAllData();
    setRetrying(false);
  };

  return (
    <div
      role="alert"
      data-testid="answers-sync-notice"
      className={cn(
        'flex flex-col gap-3 rounded-xl border border-amber-500/40 bg-amber-500/10 p-4 sm:flex-row sm:items-center sm:justify-between',
        className,
      )}
    >
      <div className="flex items-start gap-3">
        <span aria-hidden="true" className="material-symbols-outlined shrink-0 text-amber-700 dark:text-amber-400">
          cloud_off
        </span>
        <div className="text-sm leading-relaxed">
          <p className="text-foreground font-bold">
            {signedOut ? t('signed_out_title') : waiting ? t('pending_title', { count }) : t('unread_title')}
          </p>
          <p className="text-muted-foreground">
            {signedOut ? t('signed_out_help', { count }) : waiting ? t('pending_help') : t('unread_help')}
          </p>
        </div>
      </div>
      {signedOut ? (
        <Link
          href={`/${locale}/login`}
          className="border-border bg-card hover:bg-secondary shrink-0 rounded-lg border px-4 py-2 text-center text-sm font-bold"
        >
          {t('sign_in')}
        </Link>
      ) : (
        <Button variant="outline" size="sm" className="shrink-0" onClick={retry} isLoading={retrying}>
          {t('retry')}
        </Button>
      )}
    </div>
  );
}
