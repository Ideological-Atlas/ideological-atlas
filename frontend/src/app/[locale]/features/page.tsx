import type { Metadata } from 'next';
import { getTranslations, setRequestLocale } from 'next-intl/server';
import { FeaturesView } from '@/components/organisms/FeaturesView';
import { pageMetadata } from '@/lib/seo';

type Params = { params: Promise<{ locale: string }> };

export async function generateMetadata({ params }: Params): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: 'FeaturesPage' });
  const seo = await getTranslations({ locale, namespace: 'Seo' });
  return pageMetadata({ locale, path: '/features', title: t('hero_title'), description: seo('features_description') });
}

export default async function FeaturesPage({ params }: Params) {
  setRequestLocale((await params).locale);
  return <FeaturesView />;
}
