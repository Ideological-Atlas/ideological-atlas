import type { Metadata } from 'next';
import { getTranslations, setRequestLocale } from 'next-intl/server';
import Content from './content';
import { pageMetadata } from '@/lib/seo';

type Params = { params: Promise<{ locale: string }> };

export async function generateMetadata({ params }: Params): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: 'Legal' });
  return pageMetadata({
    locale,
    path: '/legal/privacy-policy',
    title: t('privacy_policy_title'),
    description: t('seo_description'),
  });
}

export default async function PrivacyPolicyPage({ params }: Params) {
  setRequestLocale((await params).locale);
  return <Content />;
}
