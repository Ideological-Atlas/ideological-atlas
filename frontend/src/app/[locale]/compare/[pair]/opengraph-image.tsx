import { getTranslations } from 'next-intl/server';
import { notFound } from 'next/navigation';
import { findComparison } from '@/lib/comparisons';
import { ogCard } from '@/lib/og-card';
import { fetchComparison } from '@/lib/public-api/server';
import { toLocale } from '@/lib/seo';

export const size = { width: 1200, height: 630 };
export const contentType = 'image/png';

export default async function ComparisonOgImage({ params }: { params: Promise<{ locale: string; pair: string }> }) {
  const { locale: requested, pair } = await params;
  const locale = toLocale(requested);
  const comparison = findComparison(pair);
  if (!comparison) notFound();
  const [t, data] = await Promise.all([
    getTranslations({ locale, namespace: 'Compare' }),
    fetchComparison(comparison.a.uuid, comparison.b.uuid, locale),
  ]);
  return ogCard({
    locale,
    eyebrow: t(`group_${comparison.group}`),
    title: t('pair_title', { a: comparison.a[locale], b: comparison.b[locale] }),
    colours: [data?.a.color, data?.b.color],
    detail: data?.affinity == null ? undefined : `${t('affinity')}: ${Math.round(data.affinity)} %`,
  });
}
