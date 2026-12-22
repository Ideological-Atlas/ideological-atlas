import type { Metadata } from 'next';
import { getTranslations, setRequestLocale } from 'next-intl/server';
import Content from './content';
import { pageMetadata } from '@/lib/seo';

type Params = { params: Promise<{ locale: string }> };

export async function generateMetadata({ params }: Params): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: 'Terms' });
  return pageMetadata({ locale, path: '/legal/terms-of-use', title: t('title'), description: t('seo_description') });
}

export default async function TermsOfUsePage({ params }: Params) {
  setRequestLocale((await params).locale);
  return <Content />;
}
