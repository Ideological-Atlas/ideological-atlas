import { COMPARISONS } from './comparisons';
import type { EntitySitemapRow } from './client/models/EntitySitemapRow';
import { alternateUrls, LOCALES, localizedUrl, POLITICAL_TEST_PATH, type LocalizedPath } from './seo';

const PAGES: LocalizedPath[] = [
  '',
  POLITICAL_TEST_PATH,
  '/encyclopedia',
  '/encyclopedia/index',
  '/compare',
  '/features',
  '/about',
  '/contribute',
  '/legal/privacy-policy',
  '/legal/terms-of-use',
];

const urlEntries = (path: LocalizedPath) => {
  const links = Object.entries(alternateUrls(path))
    .map(([language, url]) => `<xhtml:link rel="alternate" hreflang="${language}" href="${url}"/>`)
    .join('');
  return LOCALES.map(locale => `<url><loc>${localizedUrl(locale, path)}</loc>${links}</url>`).join('\n');
};

/** Each address in both languages. Slugs only have letters, digits and hyphens: nothing to escape. */
export function sitemapXml(entities: EntitySitemapRow[]): string {
  const paths = [
    ...PAGES,
    ...COMPARISONS.map(({ slug }) => ({ es: `/compare/${slug.es}`, en: `/compare/${slug.en}` })),
    ...entities.map(({ slug_es, slug_en }) => ({ es: `/entities/${slug_es}`, en: `/entities/${slug_en}` })),
  ];
  return `<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">
${paths.map(urlEntries).join('\n')}
</urlset>
`;
}
