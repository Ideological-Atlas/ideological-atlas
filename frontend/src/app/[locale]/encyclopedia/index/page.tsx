import type { Metadata } from 'next';
import { getTranslations, setRequestLocale } from 'next-intl/server';
import { Breadcrumbs } from '@/components/molecules/Breadcrumbs';
import { EncyclopediaIndex } from '@/components/organisms/EncyclopediaIndex';
import { duringBuild, fetchAllEntities } from '@/lib/public-api/server';
import { pageMetadata, toLocale } from '@/lib/seo';

export const revalidate = 3600;

type Params = { params: Promise<{ locale: string }> };

export async function generateMetadata({ params }: Params): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: 'Catalogue' });
  return pageMetadata({
    locale,
    path: '/encyclopedia/index',
    title: t('index_seo_title'),
    description: t('index_seo_description'),
  });
}

export default async function EncyclopediaIndexPage({ params }: Params) {
  const locale = toLocale((await params).locale);
  setRequestLocale(locale);
  const [t, tConnected, entities] = await Promise.all([
    getTranslations('Catalogue'),
    getTranslations('Connected'),
    duringBuild(() => fetchAllEntities(locale)),
  ]);
  return (
    <div className="mx-auto w-full max-w-6xl px-5 py-8 md:py-10">
      <Breadcrumbs
        items={[{ label: tConnected('encyclopedia'), href: `/${locale}/encyclopedia` }, { label: t('index_title') }]}
      />
      <EncyclopediaIndex entities={(entities ?? []).map(({ uuid, slug, name }) => ({ uuid, slug, name }))} />
    </div>
  );
}
