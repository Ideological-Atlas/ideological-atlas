'use client';

import { useLocale, useTranslations } from 'next-intl';
import { Link } from '@/components/atoms/SmartLink';
import { button } from '@/components/atoms/button-variants';

const catalogueCategories = [
  { id: 'thought', icon: 'auto_stories' },
  { id: 'movement', icon: 'groups' },
  { id: 'organisation', icon: 'account_balance' },
  { id: 'figure', icon: 'person' },
  { id: 'opinion', icon: 'radio' },
  { id: 'regime', icon: 'history_edu' },
] as const;

export function RoadmapSection() {
  const t = useTranslations('FeaturesPage');
  const locale = useLocale();

  return (
    <section className="grid min-w-0 gap-5 lg:grid-cols-[minmax(0,1.15fr)_minmax(0,0.85fr)]">
      <article className="border-border bg-card min-w-0 rounded-3xl border p-7 md:p-9">
        <div className="mb-9 flex items-start justify-between gap-6">
          <div>
            <p className="text-primary mb-3 text-xs font-bold tracking-[0.16em] uppercase">{t('catalogue_kicker')}</p>
            <h2 className="text-foreground text-3xl leading-tight font-black tracking-tight md:text-4xl">
              {t('catalogue_title')}
            </h2>
          </div>
          <span className="material-symbols-outlined text-primary/70 hidden text-4xl sm:block">account_tree</span>
        </div>

        <p className="text-muted-foreground max-w-2xl text-lg leading-7">{t('catalogue_subtitle')}</p>

        <div className="mt-8 grid gap-3 sm:grid-cols-2">
          {catalogueCategories.map(category => (
            <div
              key={category.id}
              className="border-border/80 bg-background/60 flex min-w-0 items-center gap-3 rounded-2xl border px-4 py-3"
            >
              <span className="text-primary material-symbols-outlined text-xl">{category.icon}</span>
              <span className="text-foreground text-sm font-bold">{t(`catalogue_categories.${category.id}`)}</span>
            </div>
          ))}
        </div>

        <Link
          href={`/${locale}/encyclopedia`}
          className="text-primary mt-8 inline-flex items-center gap-2 text-sm font-bold hover:underline"
        >
          {t('catalogue_cta')}
          <span className="material-symbols-outlined text-base">arrow_forward</span>
        </Link>
      </article>

      <article className="border-border bg-secondary/30 flex min-w-0 flex-col justify-between rounded-3xl border p-7 md:p-9">
        <div>
          <div className="bg-accent-strong/10 text-accent-strong mb-7 flex h-12 w-12 items-center justify-center rounded-2xl">
            <span className="material-symbols-outlined text-2xl">policy</span>
          </div>
          <h2 className="text-foreground text-2xl leading-tight font-black md:text-3xl">{t('trust_title')}</h2>
          <p className="text-muted-foreground mt-4 leading-7">{t('trust_desc')}</p>
        </div>

        <div className="border-border mt-8 space-y-4 border-t pt-6">
          {(['privacy', 'method', 'open'] as const).map(point => (
            <div key={point} className="flex gap-3">
              <span className="material-symbols-outlined text-accent-strong mt-0.5 text-lg">verified</span>
              <p className="text-muted-foreground text-sm leading-6">{t(`trust_points.${point}`)}</p>
            </div>
          ))}
        </div>

        <Link href={`/${locale}/about`} className={button({ variant: 'outline', className: 'mt-8 w-full' })}>
          {t('trust_cta')}
        </Link>
      </article>
    </section>
  );
}
