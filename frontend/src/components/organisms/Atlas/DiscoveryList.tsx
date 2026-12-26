'use client';

import { useState } from 'react';
import { useTranslations } from 'next-intl';
import { Button } from '@/components/atoms/Button';
import { DiscoveryCard } from '@/components/molecules/DiscoveryCard';
import type { DiscoveryAffinityResponse } from '@/lib/performance-client/models/DiscoveryAffinityResponse';
import { DISCOVERY_CATEGORIES, type DiscoveryCategory } from '@/hooks/controllers/useDiscoveryController';

const PAGE = 12;

export function DiscoveryList({ data }: { data: DiscoveryAffinityResponse }) {
  const t = useTranslations('Connected');
  const [selected, setSelected] = useState<DiscoveryCategory>('pensamiento');
  const [shown, setShown] = useState(PAGE);
  const select = (category: DiscoveryCategory) => {
    setSelected(category);
    setShown(PAGE);
  };
  const items = data.categories[selected] ?? [];
  // By category, like the general rankings: a columnist and a politician never share a list.
  const thematic = DISCOVERY_CATEGORIES.filter(category => data.thematic[category]?.length);
  const level = data.complexity?.uuid;
  return (
    <div className="space-y-16">
      <section className="space-y-5" aria-labelledby="affinity-highlights-title">
        <div className="flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <p className="text-primary text-xs font-bold tracking-[0.18em] uppercase">{t('results_label')}</p>
            <h2 id="affinity-highlights-title" className="mt-1 text-2xl font-black tracking-tight sm:text-3xl">
              {t('highlights_title')}
            </h2>
          </div>
          <p className="text-muted-foreground max-w-md text-sm leading-relaxed">{t('highlights_intro')}</p>
        </div>
      </section>
      <div className="grid items-stretch gap-6 md:grid-cols-2 xl:grid-cols-3">
        {DISCOVERY_CATEGORIES.map(category => {
          const rows = data.categories[category] ?? [];
          return (
            <section key={category} className="flex min-w-0 flex-col gap-3">
              <div className="border-border flex items-center justify-between gap-3 border-b pb-3">
                <div className="flex min-w-0 items-center gap-2">
                  <span
                    aria-hidden="true"
                    className="bg-primary/10 text-primary material-symbols-outlined inline-flex size-8 shrink-0 items-center justify-center rounded-xl text-lg"
                  >
                    {t(`icon_${category}`)}
                  </span>
                  <h2 className="truncate text-base font-bold">{t(`category_${category}`)}</h2>
                </div>
                <span className="text-muted-foreground shrink-0 text-xs font-semibold tabular-nums">{rows.length}</span>
              </div>
              {data.category_availability?.[category] && (
                <p className="text-muted-foreground text-xs leading-relaxed">
                  {t('category_participants', {
                    entities: data.category_availability[category].eligible_general_entities,
                    eligible: data.category_availability[category].eligible_general_profiles,
                    published: data.category_availability[category].published_general_profiles,
                  })}
                </p>
              )}
              {rows[0] ? (
                <DiscoveryCard item={rows[0]} featured level={level} />
              ) : (
                <div className="border-border bg-card/50 flex min-h-48 flex-1 flex-col justify-center gap-3 rounded-3xl border border-dashed p-5">
                  <span aria-hidden="true" className="material-symbols-outlined text-muted-foreground text-3xl">
                    {t(`icon_${category}`)}
                  </span>
                  <p className="text-muted-foreground text-sm leading-relaxed">
                    {t(`state_${data.category_states[category] ?? 'insufficient_coverage'}`)}
                  </p>
                </div>
              )}
              {rows.length > 0 && (
                <a
                  href="#category-ranking"
                  onClick={() => select(category)}
                  className="text-primary inline-flex w-fit items-center gap-1 py-1 text-sm font-semibold hover:underline"
                >
                  {t('view_ranking', { count: rows.length })}
                  <span aria-hidden="true" className="material-symbols-outlined text-sm">
                    arrow_downward
                  </span>
                </a>
              )}
              {rows.filter(row => row.rank === 1).length > 1 &&
                (() => {
                  const tied = rows.slice(1).filter(row => row.rank === 1);
                  return (
                    <p className="text-muted-foreground text-sm">
                      {t('tied_with')}:{' '}
                      {tied
                        .slice(0, 2)
                        .map(row => row.entity.name)
                        .join(', ')}
                      {tied.length > 2 && ` · ${t('more_ties', { count: tied.length - 2 })}`}
                    </p>
                  );
                })()}
            </section>
          );
        })}
      </div>
      <section id="category-ranking" className="scroll-mt-24 space-y-5">
        <h2 className="text-2xl font-bold">{t('rankings')}</h2>
        <div role="group" aria-label={t('categories')} className="flex flex-wrap gap-2">
          {DISCOVERY_CATEGORIES.map(category => (
            <button
              key={category}
              type="button"
              aria-pressed={selected === category}
              onClick={() => select(category)}
              className={`rounded-full border px-4 py-2 text-sm transition-colors focus-visible:outline-2 ${selected === category ? 'border-primary bg-primary text-primary-foreground' : 'border-border hover:bg-muted'}`}
            >
              {t(`category_${category}`)} · {data.categories[category]?.length ?? 0}
            </button>
          ))}
        </div>
        <div className="grid gap-4 lg:grid-cols-2">
          {items.length ? (
            items.slice(0, shown).map(item => <DiscoveryCard key={item.profile_uuid} item={item} level={level} />)
          ) : (
            <p className="text-muted-foreground py-6">
              {t(`state_${data.category_states[selected] ?? 'insufficient_coverage'}`)}
            </p>
          )}
        </div>
        {items.length > shown && (
          <Button variant="outline" size="lg" className="w-full" onClick={() => setShown(count => count + PAGE)}>
            {t('show_more', { count: Math.min(PAGE, items.length - shown) })}
          </Button>
        )}
      </section>
      {thematic.length > 0 && (
        <section className="space-y-4 border-t pt-8">
          <h2 className="text-2xl font-bold">{t('thematic')}</h2>
          <p className="text-muted-foreground text-sm">{t('thematic_description')}</p>
          {thematic.map(category => (
            <section key={category} aria-labelledby={`thematic-${category}`} className="space-y-4">
              <h3 id={`thematic-${category}`} className="text-lg font-bold">
                {t(`category_${category}`)}
              </h3>
              {data.thematic[category].map(item => (
                <div key={item.profile_uuid}>
                  <p className="mb-2 text-sm font-semibold">{item.scope_label}</p>
                  <DiscoveryCard item={item} level={level} />
                </div>
              ))}
            </section>
          ))}
        </section>
      )}
    </div>
  );
}
