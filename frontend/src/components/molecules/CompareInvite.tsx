'use client';

import { useLocale, useTranslations } from 'next-intl';
import { Link } from '@/components/atoms/SmartLink';
import { isNumericAnswer, MINIMUM_ANSWERS } from '@/lib/domain/comparison-minimum';
import { useAtlasStore } from '@/store/useAtlasStore';
import { useStoreHydrated } from '@/hooks/features/useComparisonSource';

/** Asks whoever opens a shared result to answer too, unless they already have enough to compare. */
export function CompareInvite({ uuid, username }: { uuid: string; username?: string }) {
  const t = useTranslations('Share');
  const locale = useLocale();
  const hydrated = useStoreHydrated();
  const answered = useAtlasStore(s => Object.values(s.answers).filter(isNumericAnswer).length);
  if (!hydrated || answered >= MINIMUM_ANSWERS) return null;

  return (
    <section
      aria-labelledby="compare-invite"
      className="border-primary bg-primary/5 flex flex-col gap-5 rounded-2xl border p-6 sm:flex-row sm:items-center sm:justify-between"
    >
      <div className="space-y-1">
        <h2 id="compare-invite" className="text-xl font-black">
          {username ? t('invite_title_named', { username }) : t('invite_title')}
        </h2>
        <p className="text-muted-foreground leading-relaxed">{t('invite_help')}</p>
      </div>
      <Link
        href={`/${locale}/test?compare=${uuid}`}
        className="bg-primary text-primary-foreground hover:bg-primary-hover inline-flex min-h-12 shrink-0 items-center justify-center rounded-lg px-6 font-bold transition-colors"
      >
        {t('invite_action')}
      </Link>
    </section>
  );
}
