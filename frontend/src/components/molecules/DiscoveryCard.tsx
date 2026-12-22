'use client';

import { AtlasMedia } from './AtlasMedia';
import { useLocale, useTranslations } from 'next-intl';
import type { CSSProperties } from 'react';
import { Link } from '@/components/atoms/SmartLink';
import type { ProfileAffinity } from '@/lib/performance-client/models/ProfileAffinity';
import { entityHref } from '@/lib/entity-links';
import { formatPeriod } from '@/lib/period';

export function DiscoveryCard({
  item,
  featured = false,
  level,
}: {
  item: ProfileAffinity;
  featured?: boolean;
  level?: string;
}) {
  const locale = useLocale();
  const t = useTranslations('Connected');
  const period = formatPeriod(item.period_start, item.period_end);
  // General profiles are labelled after the entity, whose name is right above.
  const stageLabel = /^(Perfil (completo|general) de|(Complete|General) profile of) /.test(item.stage_label)
    ? t('general_profile')
    : item.stage_label;
  const accent = item.entity.color || 'var(--primary)';
  return (
    <article
      data-testid="affinity-card"
      style={{ borderTopColor: accent } as CSSProperties}
      className={`border-border bg-card group relative min-w-0 overflow-hidden rounded-3xl border border-t-4 shadow-sm transition-shadow hover:shadow-lg ${featured ? 'grid h-full grid-cols-1 sm:grid-cols-[minmax(0,0.82fr)_minmax(0,1.18fr)]' : 'grid grid-cols-[64px_minmax(0,1fr)] gap-4 p-4 sm:grid-cols-[80px_minmax(0,1fr)]'}`}
    >
      <div className={`bg-muted relative overflow-hidden ${featured ? 'min-h-48 sm:min-h-full' : 'h-20 rounded-lg'}`}>
        <AtlasMedia entity={item.entity} />
        {featured && (
          <div className="absolute top-4 left-4 inline-flex items-center gap-1 rounded-full bg-black/70 px-2.5 py-1 text-[11px] font-bold tracking-wide text-white backdrop-blur-sm">
            <span aria-hidden="true" className="material-symbols-outlined text-sm">
              workspace_premium
            </span>
            {t('top_match')}
          </div>
        )}
      </div>
      <div className={`min-w-0 ${featured ? 'flex flex-col justify-between gap-5 p-5 sm:p-6' : 'space-y-2'}`}>
        <div
          className={`flex items-start gap-3 ${featured ? 'flex-col gap-2' : 'flex-col sm:flex-row sm:justify-between'}`}
        >
          <div className="min-w-0">
            <p className="text-primary mb-1 text-[11px] font-bold tracking-[0.14em] uppercase">
              {t(`category_${item.entity.entity_type}`)}
            </p>
            <Link
              href={entityHref(locale, item.entity)}
              className={`${featured ? 'text-xl' : 'text-lg'} hover:text-primary leading-tight font-bold break-words focus-visible:outline-2`}
            >
              {item.entity.name}
            </Link>
            <p className="text-muted-foreground mt-2 text-sm break-words">{stageLabel}</p>
            {period && <p className="text-muted-foreground text-xs">{period}</p>}
          </div>
          <div className={`shrink-0 ${featured ? 'flex items-baseline gap-2' : 'sm:text-right'}`}>
            <span className="text-muted-foreground block text-[10px] font-semibold tracking-widest uppercase">
              {t('affinity')}
            </span>
            <span className="text-2xl font-black tabular-nums" data-testid="affinity-percent">
              {item.affinity?.toLocaleString(locale, { maximumFractionDigits: 1 })}%
            </span>
          </div>
        </div>
        <div className="space-y-2">
          <div
            className="bg-muted h-2 overflow-hidden rounded-full"
            role="meter"
            aria-label={t('affinity')}
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={item.affinity ?? 0}
          >
            <div
              className="h-full rounded-full transition-[width] duration-500"
              style={{ width: `${item.affinity ?? 0}%`, backgroundColor: accent }}
            />
          </div>
          <p className="text-muted-foreground text-xs leading-relaxed">
            {t('coverage', {
              count: item.comparable_axes,
              total: item.user_axes,
              coverage: Math.round(item.coverage * 100),
            })}
          </p>
          {item.tied && <p className="text-primary text-xs font-semibold">{t('tie', { rank: item.rank ?? 1 })}</p>}
        </div>
        <Link
          href={`/${locale}/profiles/${item.profile_uuid}${level ? `?level=${level}` : ''}`}
          className="border-primary text-primary hover:bg-primary hover:text-primary-foreground mt-auto inline-flex w-fit items-center gap-2 rounded-full border px-4 py-2 text-sm font-bold underline-offset-4 transition-colors focus-visible:outline-2"
        >
          {t('compare')}{' '}
          <span aria-hidden="true" className="material-symbols-outlined text-base">
            north_east
          </span>
        </Link>
      </div>
    </article>
  );
}
