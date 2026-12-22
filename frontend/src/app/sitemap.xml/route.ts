import { CATALOGUE_REVALIDATE, fetchSitemapEntities } from '@/lib/public-api/server';
import { sitemapXml } from '@/lib/sitemap';

export const dynamic = 'force-dynamic';

const RETRY_SECONDS = 60;

export async function GET(): Promise<Response> {
  // Without the API the fixed pages are still listed, for a short while.
  const entities = await fetchSitemapEntities().catch(() => null);
  return new Response(sitemapXml(entities ?? []), {
    headers: {
      'Content-Type': 'application/xml; charset=utf-8',
      'Cache-Control': `public, max-age=0, s-maxage=${entities ? CATALOGUE_REVALIDATE : RETRY_SECONDS}`,
    },
  });
}
