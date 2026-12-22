import type { Metadata } from 'next';
import { env } from '@/env';

export const LOCALES = ['es', 'en'] as const;
export type Locale = (typeof LOCALES)[number];
export const DEFAULT_LOCALE: Locale = 'es';

export const SITE_URL = env.NEXT_PUBLIC_SITE_URL.replace(/\/$/, '');
export const SITE_NAME: Record<Locale, string> = { es: 'Atlas Ideológico', en: 'Ideological Atlas' };
const OG_LOCALE: Record<Locale, string> = { es: 'es_ES', en: 'en_GB' };
/** The landing page people search for has its own address in each language. */
export const POLITICAL_TEST_PATH: Record<Locale, string> = { es: '/test-politico', en: '/political-test' };
const DESCRIPTION_LENGTH = 160;

export const isLocale = (value: string): value is Locale => (LOCALES as readonly string[]).includes(value);
export const toLocale = (value: string): Locale => (isLocale(value) ? value : DEFAULT_LOCALE);

/** Path of a page without its language prefix: the same for both, or one per language. */
export type LocalizedPath = string | Record<Locale, string>;

export const localizedUrl = (locale: Locale, path: LocalizedPath): string =>
  `${SITE_URL}/${locale}${typeof path === 'string' ? path : path[locale]}`;

export function alternateUrls(path: LocalizedPath): Record<string, string> {
  return {
    es: localizedUrl('es', path),
    en: localizedUrl('en', path),
    'x-default': localizedUrl(DEFAULT_LOCALE, path),
  };
}

/** Cuts at a word boundary, the way search engines show it. */
export function metaDescription(text: string): string {
  const clean = text.replace(/\s+/g, ' ').trim();
  if (clean.length <= DESCRIPTION_LENGTH) return clean;
  const cut = clean.slice(0, DESCRIPTION_LENGTH - 1);
  return `${cut.slice(0, cut.lastIndexOf(' ')).replace(/[\s,;:.]+$/, '')}…`;
}

interface PageMetadata {
  locale: string;
  path: LocalizedPath;
  title: string;
  description: string;
  /** The title already names the site. */
  absoluteTitle?: boolean;
  type?: 'website' | 'article' | 'profile';
  /** `false` keeps the image of an `opengraph-image` file next to the page. */
  image?: false;
  index?: boolean;
}

export function pageMetadata({
  locale: requested,
  path,
  title,
  description: longDescription,
  absoluteTitle = false,
  type = 'website',
  image,
  index = true,
}: PageMetadata): Metadata {
  const locale = toLocale(requested);
  const description = metaDescription(longDescription);
  const url = localizedUrl(locale, path);
  const images =
    image === false ? undefined : [{ url: `${SITE_URL}/images/og-${locale}.jpg`, width: 1200, height: 630 }];
  return {
    title: absoluteTitle ? { absolute: title } : title,
    description,
    alternates: { canonical: url, languages: alternateUrls(path) },
    robots: index ? undefined : { index: false, follow: true },
    openGraph: {
      type,
      url,
      title,
      description,
      siteName: SITE_NAME[locale],
      locale: OG_LOCALE[locale],
      alternateLocale: OG_LOCALE[locale === 'es' ? 'en' : 'es'],
      ...(images && { images }),
    },
    twitter: { card: 'summary_large_image', title, description, ...(images && { images: images.map(i => i.url) }) },
  };
}

export const NO_INDEX: Metadata = { robots: { index: false, follow: true } };
