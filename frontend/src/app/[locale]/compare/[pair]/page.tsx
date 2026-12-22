import type { Metadata } from 'next';
import { getTranslations, setRequestLocale } from 'next-intl/server';
import { notFound, permanentRedirect } from 'next/navigation';
import { Breadcrumbs } from '@/components/molecules/Breadcrumbs';
import { EntityVersus } from '@/components/organisms/EntityVersus';
import { findComparison } from '@/lib/comparisons';
import { fetchComparison } from '@/lib/public-api/server';
import { pageMetadata, toLocale } from '@/lib/seo';

export const revalidate = 3600;
export const generateStaticParams = () => [];

type Params = { params: Promise<{ locale: string; pair: string }> };

export async function generateMetadata({ params }: Params): Promise<Metadata> {
  const { locale: requested, pair } = await params;
  const locale = toLocale(requested);
  const comparison = findComparison(pair);
  if (!comparison) return {};
  const t = await getTranslations({ locale, namespace: 'Compare' });
  const names = { a: comparison.a[locale], b: comparison.b[locale] };
  return pageMetadata({
    locale,
    path: { es: `/compare/${comparison.slug.es}`, en: `/compare/${comparison.slug.en}` },
    title: t('pair_seo_title', names),
    description: t('pair_seo_description', names),
    type: 'article',
    image: false,
  });
}

export default async function ComparisonPage({ params }: Params) {
  const { locale: requested, pair } = await params;
  const locale = toLocale(requested);
  setRequestLocale(locale);
  const comparison = findComparison(pair);
  if (!comparison) notFound();
  if (comparison.slug[locale] !== pair) permanentRedirect(`/${locale}/compare/${comparison.slug[locale]}`);
  const data = await fetchComparison(comparison.a.uuid, comparison.b.uuid, locale);
  if (!data) notFound();
  const t = await getTranslations('Compare');
  return (
    <div className="mx-auto w-full max-w-4xl px-5 py-8 md:py-10">
      <Breadcrumbs
        items={[
          { label: t('title'), href: `/${locale}/compare` },
          { label: t('pair_title', { a: comparison.a[locale], b: comparison.b[locale] }) },
        ]}
      />
      <EntityVersus comparison={comparison} data={data} />
    </div>
  );
}
