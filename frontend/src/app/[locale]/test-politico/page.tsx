import type { Metadata } from 'next';
import { getTranslations, setRequestLocale } from 'next-intl/server';
import { permanentRedirect } from 'next/navigation';
import { PoliticalTestView } from '@/components/organisms/PoliticalTestView';
import { pageMetadata, POLITICAL_TEST_PATH, toLocale } from '@/lib/seo';

/** The page in Spanish. The other language has its own address. */
const LOCALE = 'es';

type Params = { params: Promise<{ locale: string }> };

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations({ locale: LOCALE, namespace: 'PoliticalTest' });
  return pageMetadata({
    locale: LOCALE,
    path: POLITICAL_TEST_PATH,
    title: t('seo_title'),
    description: t('seo_description'),
  });
}

export default async function PoliticalTestPage({ params }: Params) {
  const locale = toLocale((await params).locale);
  setRequestLocale(locale);
  if (locale !== LOCALE) permanentRedirect(`/${locale}${POLITICAL_TEST_PATH[locale]}`);
  return <PoliticalTestView />;
}
