import type { Metadata } from 'next';
import { getTranslations, setRequestLocale } from 'next-intl/server';
import { AboutView } from '@/components/organisms/AboutView';
import { pageMetadata } from '@/lib/seo';

type Params = { params: Promise<{ locale: string }> };

export async function generateMetadata({ params }: Params): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: 'AboutPage' });
  return pageMetadata({ locale, path: '/about', title: t('hero.title'), description: t('seo_description') });
}

export default async function AboutPage({ params }: Params) {
  setRequestLocale((await params).locale);
  return <AboutView />;
}
