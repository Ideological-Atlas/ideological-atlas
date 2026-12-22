import 'server-only';
import { env } from '@/env';
import type { Locale } from '@/lib/seo';
import type { EntityComparison, PublicEntityDetail, PublicEntityPage, SitemapEntity } from './types';

/** One hour, the same as the CDN: an edit in the panel is public soon and the API stays almost idle. */
export const CATALOGUE_REVALIDATE = 3_600;
const TIMEOUT_MS = 25_000;

async function get<T>(path: string, locale: Locale): Promise<T | null> {
  const response = await fetch(`${env.NEXT_PUBLIC_API_BASE_URL}${path}`, {
    headers: { 'Accept-Language': locale },
    next: { revalidate: CATALOGUE_REVALIDATE, tags: ['catalogue'] },
    signal: AbortSignal.timeout(TIMEOUT_MS),
  });
  if (response.status === 404 || response.status === 422) return null;
  // Throwing keeps the previous static page instead of caching an error.
  if (!response.ok) throw new Error(`${path} answered ${response.status}`);
  return (await response.json()) as T;
}

export const fetchEntity = (key: string, locale: Locale) =>
  get<PublicEntityDetail>(`/api/entities/${encodeURIComponent(key)}/`, locale);

export const fetchEntityPage = (locale: Locale, limit: number, offset = 0) =>
  get<PublicEntityPage>(`/api/entities/?limit=${limit}&offset=${offset}`, locale);

export const fetchSitemapEntities = () => get<SitemapEntity[]>('/api/entities/sitemap/', 'es');

export const fetchComparison = (a: string, b: string, locale: Locale) =>
  get<EntityComparison>(`/api/entities/compare/${a}/${b}/`, locale);
