import type { Metadata } from 'next';
import { getTranslations, setRequestLocale } from 'next-intl/server';
import { JsonLd } from '@/components/atoms/JsonLd';
import { TrackView } from '@/components/atoms/TrackView';
import { CTA } from '@/components/organisms/CTA';
import { Features } from '@/components/organisms/Features';
import { Hero } from '@/components/organisms/Hero';
import { HomeTemplate } from '@/components/templates/HomeTemplate';
import { localizedUrl, pageMetadata, SITE_NAME, SITE_URL, toLocale } from '@/lib/seo';

type Params = { params: Promise<{ locale: string }> };

export async function generateMetadata({ params }: Params): Promise<Metadata> {
  const locale = toLocale((await params).locale);
  const t = await getTranslations({ locale, namespace: 'Seo' });
  return pageMetadata({
    locale,
    path: '',
    title: `${SITE_NAME[locale]} | ${t('home_title')}`,
    description: t('home_description'),
    absoluteTitle: true,
  });
}

export default async function Home({ params }: Params) {
  const locale = toLocale((await params).locale);
  setRequestLocale(locale);
  const t = await getTranslations('Seo');
  const organization = `${SITE_URL}/#organization`;
  return (
    <>
      <JsonLd
        data={{
          '@context': 'https://schema.org',
          '@graph': [
            {
              '@type': 'Organization',
              '@id': organization,
              name: SITE_NAME[locale],
              url: SITE_URL,
              logo: `${SITE_URL}/logo.png`,
            },
            {
              '@type': 'WebSite',
              '@id': `${SITE_URL}/#website`,
              name: SITE_NAME[locale],
              description: t('home_description'),
              url: localizedUrl(locale, ''),
              inLanguage: locale,
              publisher: { '@id': organization },
              potentialAction: {
                '@type': 'SearchAction',
                target: `${localizedUrl(locale, '/encyclopedia')}?q={search_term_string}`,
                'query-input': 'required name=search_term_string',
              },
            },
          ],
        }}
      />
      <TrackView name="home_view" />
      <HomeTemplate hero={<Hero />} features={<Features />} cta={<CTA />} />
    </>
  );
}
