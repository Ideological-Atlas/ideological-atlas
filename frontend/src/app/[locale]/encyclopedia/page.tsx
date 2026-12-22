import type { Metadata } from 'next';
import { getTranslations, setRequestLocale } from 'next-intl/server';
import { ConnectedEncyclopedia } from '@/components/organisms/Connected/ConnectedEncyclopedia';
import { CATALOGUE_PAGE_SIZE } from '@/lib/catalogue-query';
import { duringBuild, fetchEntityPage } from '@/lib/public-api/server';
import { pageMetadata, toLocale } from '@/lib/seo';

export const revalidate = 3600;

type Params = { params: Promise<{ locale: string }> };

export async function generateMetadata({ params }: Params): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: 'Catalogue' });
  return pageMetadata({ locale, path: '/encyclopedia', title: t('seo_title'), description: t('seo_description') });
}

export default async function EncyclopediaPage({ params }: Params) {
  const locale = toLocale((await params).locale);
  setRequestLocale(locale);
  const page = await duringBuild(() => fetchEntityPage(locale, CATALOGUE_PAGE_SIZE));
  return <ConnectedEncyclopedia initial={page ?? undefined} />;
}
