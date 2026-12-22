import { getTranslations } from 'next-intl/server';
import { notFound } from 'next/navigation';
import { ogCard } from '@/lib/og-card';
import { fetchEntity } from '@/lib/public-api/server';
import { toLocale } from '@/lib/seo';

export const size = { width: 1200, height: 630 };
export const contentType = 'image/png';

export default async function EntityOgImage({ params }: { params: Promise<{ locale: string; slug: string }> }) {
  const { locale: requested, slug } = await params;
  const locale = toLocale(requested);
  const data = await fetchEntity(decodeURIComponent(slug), locale);
  if (!data) notFound();
  const t = await getTranslations({ locale, namespace: 'Connected' });
  return ogCard({
    locale,
    eyebrow: t(`category_${data.entity.entity_type}`),
    title: data.entity.name,
    colours: [data.entity.color],
  });
}
