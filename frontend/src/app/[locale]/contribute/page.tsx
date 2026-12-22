import type { Metadata } from 'next';
import { getTranslations, setRequestLocale } from 'next-intl/server';
import { ContributeView } from '@/components/organisms/ContributeView';
import { pageMetadata } from '@/lib/seo';

type Params = { params: Promise<{ locale: string }> };

export async function generateMetadata({ params }: Params): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: 'ContributePage' });
  return pageMetadata({ locale, path: '/contribute', title: t('hero_title'), description: t('seo_description') });
}

export default async function ContributePage({ params }: Params) {
  setRequestLocale((await params).locale);
  return <ContributeView />;
}
