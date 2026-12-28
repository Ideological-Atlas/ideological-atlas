'use client';

import { useEffect, useRef } from 'react';
import { useLocale, useTranslations } from 'next-intl';
import { Button } from '@/components/atoms/Button';
import { Link } from '@/components/atoms/SmartLink';
import { DiscoveryCard } from '@/components/molecules/DiscoveryCard';
import { DiscoveryListSkeleton } from '@/components/molecules/DiscoveryListSkeleton';
import { LoadError } from '@/components/molecules/LoadError';
import { ShareModal } from '@/components/molecules/ShareModal';
import { DISCOVERY_CATEGORIES, useDiscoveryController } from '@/hooks/controllers/useDiscoveryController';
import { useAtlasComplete } from '@/hooks/features/atlas/useAtlasComplete';
import { useShareResult } from '@/hooks/features/atlas/useShareResult';
import type { QuickTestAxis } from '@/lib/client/services/QuickTestService';
import { isNumericAnswer, MINIMUM_ANSWERS } from '@/lib/domain/comparison-minimum';
import { useAtlasStore } from '@/store/useAtlasStore';
import { useAuthStore } from '@/store/useAuthStore';

interface QuickTestResultProps {
  axes: QuickTestAxis[];
  complexity: string;
  /** Shared result the visitor wants to compare with. */
  target: string | null;
  onReview: () => void;
}

const primary =
  'bg-primary text-primary-foreground hover:bg-primary-hover inline-flex min-h-12 items-center justify-center rounded-lg px-6 text-center font-bold transition-colors';
const secondary =
  'border-border bg-card hover:bg-secondary inline-flex min-h-12 items-center justify-center rounded-lg border px-6 text-center font-bold transition-colors';

export function QuickTestResult({ axes, complexity, target, onReview }: QuickTestResultProps) {
  const t = useTranslations('QuickTest');
  const tConnected = useTranslations('Connected');
  const locale = useLocale();
  const heading = useRef<HTMLHeadingElement>(null);
  const isAuthenticated = useAuthStore(s => s.isAuthenticated);
  const numeric = useAtlasStore(s => axes.filter(axis => isNumericAnswer(s.answers[axis.uuid])).length);
  const enough = numeric >= Math.min(MINIMUM_ANSWERS, axes.length);
  const { data, loading, error, retry } = useDiscoveryController({ level: complexity, ready: enough });
  const sharing = useShareResult();
  const complete = useAtlasComplete();

  useEffect(() => heading.current?.focus({ preventScroll: true }), []);

  const compared = data?.levels.find(level => level.uuid === data.complexity?.uuid)?.answered_axes ?? numeric;
  const leaders = DISCOVERY_CATEGORIES.flatMap(category => data?.categories[category]?.slice(0, 1) ?? []);

  return (
    <>
      <header className="space-y-3">
        <h1 ref={heading} tabIndex={-1} className="text-3xl font-black tracking-tight outline-none sm:text-4xl">
          {enough ? t('result_title') : t('short_title')}
        </h1>
        <p className="text-muted-foreground leading-relaxed">
          {enough ? t('result_intro', { count: compared }) : t('short_help', { minimum: MINIMUM_ANSWERS })}
        </p>
      </header>

      {!enough ? (
        <Button size="lg" onClick={onReview}>
          {t('review')}
        </Button>
      ) : (
        <>
          {target && (
            <section className="border-primary bg-primary/5 flex flex-col gap-4 rounded-2xl border p-5 sm:flex-row sm:items-center sm:justify-between">
              <p className="font-bold">{t('compare_help')}</p>
              <Link href={`/${locale}/answers/${target}`} className={`${primary} shrink-0`}>
                {t('compare')}
              </Link>
            </section>
          )}

          <section aria-labelledby="quick-affinities" className="space-y-4">
            <h2 id="quick-affinities" className="text-xl font-bold">
              {t('affinities')}
            </h2>
            {error ? (
              <LoadError onRetry={retry} />
            ) : loading ? (
              <div role="status" aria-label={tConnected('calculating')}>
                <DiscoveryListSkeleton />
              </div>
            ) : leaders.length ? (
              <div className="grid gap-4">
                {leaders.map(item => (
                  <DiscoveryCard key={item.profile_uuid} item={item} level={data?.complexity?.uuid} />
                ))}
              </div>
            ) : (
              <p className="text-muted-foreground">{t('no_affinities')}</p>
            )}
            <p className="text-muted-foreground text-sm leading-relaxed">
              {t(complete ? 'caveat_complete' : 'caveat')}
            </p>
          </section>

          <div className="grid gap-3 sm:grid-cols-2">
            <Link
              href={`/${locale}${complete ? '/atlas/discovery' : '/atlas'}`}
              className={target ? secondary : primary}
            >
              {t(complete ? 'ranking' : 'deepen')}
            </Link>
            <Button
              variant="outline"
              className="border-border h-auto min-h-12 text-base"
              onClick={sharing.share}
              isLoading={sharing.isGenerating}
            >
              <span aria-hidden="true" className="material-symbols-outlined text-[20px]">
                share
              </span>
              {t('share')}
            </Button>
            <Link href={`/${locale}${complete ? '/atlas' : '/atlas/discovery'}`} className={secondary}>
              {t(complete ? 'review' : 'ranking')}
            </Link>
            {!isAuthenticated && (
              <Link href={`/${locale}/register`} className={secondary}>
                {t('save')}
              </Link>
            )}
          </div>
          {!complete && (
            <button
              type="button"
              onClick={onReview}
              className="text-primary mx-auto w-fit p-2 text-sm font-bold underline"
            >
              {t('review')}
            </button>
          )}
          <ShareModal isOpen={sharing.isOpen} onClose={sharing.close} shareUrl={sharing.url} />
        </>
      )}
    </>
  );
}
