'use client';

import { useTranslations } from 'next-intl';
import { Link } from '@/components/atoms/SmartLink';
import { useLocale } from 'next-intl';
import type { DiscoveryAffinityResponse } from '@/lib/performance-client/models/DiscoveryAffinityResponse';
import { DISCOVERY_CATEGORIES } from '@/hooks/controllers/useDiscoveryController';

export function DiscoveryCelebration({
  data,
  colors,
  animated,
}: {
  data: DiscoveryAffinityResponse;
  colors: string[];
  animated: boolean;
}) {
  const t = useTranslations('Connected');
  const locale = useLocale();
  const leaders = DISCOVERY_CATEGORIES.flatMap(category =>
    (data.categories[category] ?? []).filter(row => row.rank === 1).map(row => ({ category, row })),
  );
  if (!leaders.length) return null;
  const winners = DISCOVERY_CATEGORIES.flatMap(category => {
    const best = (data.categories[category] ?? []).find(row => row.rank === 1);
    return best ? [{ category, row: best }] : [];
  });
  const tied = leaders.length - winners.length;
  const comparable = DISCOVERY_CATEGORIES.reduce(
    (total, category) => total + (data.categories[category]?.length ?? 0),
    0,
  );
  const categories = DISCOVERY_CATEGORIES.filter(category => (data.categories[category] ?? []).length > 0).length;
  const palette = [...new Set(colors)].slice(0, 8);
  return (
    <section
      data-testid="discovery-celebration"
      aria-labelledby="discovery-celebration-title"
      className="border-border bg-card rounded-xl border p-5"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 id="discovery-celebration-title" className="flex items-center gap-2 text-lg font-bold">
            <span aria-hidden="true" className="material-symbols-outlined text-primary">
              celebration
            </span>
            {t('celebration_title')}
          </h2>
          <p className="text-muted-foreground mt-1 text-sm">
            {t('celebration_description', { count: comparable, categories })}
          </p>
        </div>
        <p
          aria-hidden="true"
          className="flex flex-wrap items-center gap-1.5"
          data-testid="discovery-celebration-palette"
        >
          {palette.map(color => (
            <span key={color} className="h-3 w-3 rounded-full" style={{ backgroundColor: color }} />
          ))}
        </p>
      </div>
      <ul className="mt-4 grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
        {winners.map(({ category, row }) => (
          <li key={row.profile_uuid} className="min-w-0">
            <Link
              href={`/${locale}/profiles/${row.profile_uuid}${data.complexity ? `?level=${data.complexity.uuid}` : ''}`}
              className="border-border hover:bg-muted flex h-full items-center gap-3 rounded-lg border p-3 focus-visible:outline-2"
            >
              <span
                aria-hidden="true"
                className="h-8 w-1.5 shrink-0 rounded-full"
                style={{ backgroundColor: row.entity.color ?? undefined }}
              />
              <span className="min-w-0">
                <span className="text-muted-foreground block text-xs">{t(`category_${category}`)}</span>
                <span className="block font-semibold break-words">{row.entity.name}</span>
              </span>
              <span className="ml-auto shrink-0 font-bold tabular-nums">
                {row.affinity?.toLocaleString(locale, { maximumFractionDigits: 1 })}%
              </span>
            </Link>
          </li>
        ))}
      </ul>
      {tied > 0 && <p className="text-muted-foreground mt-2 text-xs">{t('celebration_tied', { count: tied })}</p>}
      <p className="text-muted-foreground mt-3 text-xs leading-relaxed">
        {animated || !colors.length ? t('celebration_palette') : t('celebration_reduced')}
      </p>
    </section>
  );
}
