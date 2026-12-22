import type { MetadataRoute } from 'next';
import { SITE_URL } from '@/lib/seo';

/** Private pages are not listed here: search engines must read them to see they are `noindex`. */
export default function robots(): MetadataRoute.Robots {
  return {
    rules: { userAgent: '*', allow: '/', disallow: ['/api/', '/*/admin'] },
    sitemap: `${SITE_URL}/sitemap.xml`,
  };
}
