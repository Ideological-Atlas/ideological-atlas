'use client';

import { useEffect } from 'react';
import { useLocale, useTranslations } from 'next-intl';
import { LoadError } from '@/components/molecules/LoadError';
import { useDiscoveryController } from '@/hooks/controllers/useDiscoveryController';
import { AnswersSyncNotice } from '@/components/molecules/AnswersSyncNotice';
import { trackOnce } from '@/lib/events';
import { DiscoveryCelebration } from '@/components/molecules/DiscoveryCelebration';
import { DiscoveryListSkeleton } from '@/components/molecules/DiscoveryListSkeleton';
import { DiscoveryProgress } from '@/components/molecules/DiscoveryProgress';
import { DiscoveryList } from './DiscoveryList';
import { Link } from '@/components/atoms/SmartLink';

export function DiscoveryView() {
  const t = useTranslations('Connected');
  const locale = useLocale();
  const { data, empty, waiting, loading, error, retry, setLevel, answered, celebration } = useDiscoveryController();
  const seen = Boolean(data?.complexity);
  useEffect(() => {
    if (seen) trackOnce('discovery_viewed');
  }, [seen]);
  return (
    <div className="mx-auto w-full max-w-7xl space-y-10 px-4 py-10 sm:px-8 lg:py-14">
      <header className="border-border bg-card relative isolate overflow-hidden rounded-[2rem] border px-6 py-8 shadow-sm sm:px-10 sm:py-10">
        <div
          aria-hidden="true"
          className="bg-primary/10 absolute -top-24 -right-20 -z-10 size-72 rounded-full blur-3xl"
        />
        <div
          aria-hidden="true"
          className="bg-accent absolute -bottom-28 left-1/3 -z-10 size-80 rounded-full blur-3xl"
        />
        <div className="max-w-3xl space-y-4">
          <Link
            href={`/${locale}/atlas`}
            className="text-primary inline-flex items-center gap-1 text-sm font-semibold hover:underline"
          >
            <span aria-hidden="true">←</span> {t('edit_answers')}
          </Link>
          <p className="text-primary text-xs font-bold tracking-[0.2em] uppercase">{t('discovery_label')}</p>
          <h1 className="text-4xl font-black tracking-tight sm:text-5xl">{t('title')}</h1>
          <p className="text-muted-foreground max-w-2xl text-base leading-relaxed sm:text-lg">{t('intro')}</p>
        </div>
      </header>
      <AnswersSyncNotice />
      {empty ? (
        <section className="border-border bg-card flex flex-col items-start gap-4 rounded-2xl border p-6 shadow-sm sm:p-8">
          <h2 className="text-2xl font-bold">{t('start_title')}</h2>
          <p className="text-muted-foreground max-w-2xl leading-relaxed">
            {t(answered ? 'start_more' : 'start_quick')}
          </p>
          <div className="flex flex-wrap gap-3">
            <Link
              href={`/${locale}/test`}
              className="bg-primary text-primary-foreground hover:bg-primary-hover inline-flex min-h-11 items-center rounded-lg px-5 font-bold"
            >
              {t('quick_test')}
            </Link>
            <Link
              href={`/${locale}/atlas`}
              className="border-border hover:bg-muted inline-flex min-h-11 items-center rounded-lg border px-5 font-bold"
            >
              {t('answer')}
            </Link>
          </div>
        </section>
      ) : error ? (
        <LoadError onRetry={retry} />
      ) : waiting ? (
        <DiscoveryListSkeleton />
      ) : loading ? (
        <div role="status" aria-label={t('calculating')} className="space-y-6">
          <DiscoveryProgress answered={answered} />
          <DiscoveryListSkeleton />
        </div>
      ) : (
        data && (
          <>
            {celebration && (
              <DiscoveryCelebration data={data} colors={celebration.colors} animated={celebration.animated} />
            )}
            <section className="border-border bg-card flex flex-col gap-5 rounded-2xl border p-5 shadow-sm sm:flex-row sm:items-center sm:justify-between sm:p-6">
              <div>
                <label
                  htmlFor="discovery-level"
                  className="text-muted-foreground block text-xs font-bold tracking-widest uppercase"
                >
                  {t('level')}
                </label>
                <select
                  id="discovery-level"
                  value={data.complexity?.uuid ?? ''}
                  onChange={event => setLevel(event.target.value || undefined)}
                  className="bg-background border-border mt-2 w-full max-w-full rounded-xl border px-4 py-3 text-sm font-semibold shadow-sm sm:w-auto"
                >
                  {!data.complexity && <option value="">{t('choose_level')}</option>}
                  {data.levels.map(level => (
                    <option key={level.uuid} value={level.uuid}>
                      {level.name} · {level.answered_axes}/{level.active_axes}
                    </option>
                  ))}
                </select>
              </div>
              <p className="text-muted-foreground max-w-lg text-sm leading-relaxed">{t('level_rule')}</p>
            </section>
            {!data.complexity && (
              <div className="border-border rounded-xl border p-6">
                <h2 className="text-xl font-bold">{t('start_title')}</h2>
                <p className="text-muted-foreground my-3">{t('start_description')}</p>
                <Link
                  href={`/${locale}${answered ? '/atlas' : '/test'}`}
                  className="bg-primary text-primary-foreground inline-flex rounded-lg px-5 py-3 font-semibold"
                >
                  {t(answered ? 'answer' : 'quick_test')}
                </Link>
              </div>
            )}
            {Object.keys(data.errors).length > 0 && (
              <p role="status" className="border-border rounded-lg border p-4 text-sm">
                {t('partial_error')}{' '}
                <button onClick={retry} className="text-primary underline">
                  {t('retry')}
                </button>
              </p>
            )}
            <DiscoveryList data={data} />
            <p className="text-muted-foreground border-t pt-6 text-sm leading-relaxed">{t('interpretation')}</p>
          </>
        )
      )}
    </div>
  );
}
