'use client';

import { useEffect, useSyncExternalStore } from 'react';
import { useTranslations } from 'next-intl';
import { Skeleton } from '@/components/atoms/Skeleton';
import { AnswersSyncNotice } from '@/components/molecules/AnswersSyncNotice';
import { LoadError } from '@/components/molecules/LoadError';
import { useQuickTest } from '@/hooks/controllers/useQuickTest';
import { QuickTestQuestion } from './QuickTestQuestion';
import { QuickTestResult } from './QuickTestResult';

const UUID = /^[0-9a-f]{8}-?[0-9a-f]{4}-?[0-9a-f]{4}-?[0-9a-f]{4}-?[0-9a-f]{12}$/i;

/** Result the visitor came to compare with (`?compare=`), if the link carries a valid one. */
const readTarget = () => {
  const value = new URLSearchParams(window.location.search).get('compare');
  return value && UUID.test(value) ? value : null;
};
const never = () => () => undefined;

export function QuickTestView() {
  const t = useTranslations('QuickTest');
  const target = useSyncExternalStore(never, readTarget, () => null);
  const test = useQuickTest();

  useEffect(() => {
    window.scrollTo({ top: 0 });
  }, [test.index, test.finished]);

  return (
    <div className="mx-auto flex w-full max-w-3xl flex-1 flex-col gap-6 px-4 py-8 sm:py-12">
      <AnswersSyncNotice />
      {test.error ? (
        <LoadError onRetry={test.retry} />
      ) : !test.ready ? (
        <div role="status" aria-label={t('loading')} className="space-y-6">
          <Skeleton className="h-3 w-full rounded-full" />
          <Skeleton className="h-40 w-full rounded-2xl" />
          <Skeleton className="h-24 w-full rounded-2xl" />
        </div>
      ) : test.finished && test.test ? (
        <QuickTestResult
          axes={test.axes}
          complexity={test.test.complexity_uuid}
          target={target}
          onReview={test.restart}
        />
      ) : (
        test.axis && (
          <QuickTestQuestion
            key={test.axis.uuid}
            axis={test.axis}
            answer={test.answer}
            index={test.index}
            total={test.axes.length}
            comparing={Boolean(target)}
            onChoose={test.choose}
            onClear={test.clear}
            onNext={test.next}
            onPrevious={test.index > 0 ? test.previous : undefined}
          />
        )
      )}
    </div>
  );
}
