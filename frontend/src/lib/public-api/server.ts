import 'server-only';
import { unstable_cache } from 'next/cache';
import { PHASE_PRODUCTION_BUILD } from 'next/constants';
import { env } from '@/env';
import type { Locale } from '@/lib/seo';
import type { EntityCard } from '@/lib/client/models/EntityCard';
import type { EntityComparison } from '@/lib/client/models/EntityComparison';
import type { EntityDetail } from '@/lib/client/models/EntityDetail';
import type { EntityPage } from '@/lib/client/models/EntityPage';
import type { EntitySitemapRow } from '@/lib/client/models/EntitySitemapRow';

/** One hour, the same as the CDN: an edit in the panel is public soon and the API stays almost idle. */
export const CATALOGUE_REVALIDATE = 3_600;
const TIMEOUT_MS = 25_000;

const isBuild = () => process.env.NEXT_PHASE === PHASE_PRODUCTION_BUILD;

async function get<T>(path: string, locale: Locale): Promise<T | null> {
  // The build reads the API that is still in production. Its answers get their own address, so
  // that the new version does not find them in the cache.
  const url = new URL(path, env.NEXT_PUBLIC_API_BASE_URL);
  if (isBuild()) url.searchParams.set('at_build', '1');
  const response = await fetch(url, {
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
  get<EntityDetail>(`/api/entities/${encodeURIComponent(key)}/`, locale);

export async function fetchEntityPage(locale: Locale, limit: number, offset = 0): Promise<EntityPage | null> {
  const page = await get<EntityPage>(`/api/entities/?limit=${limit}&offset=${offset}`, locale);
  if (page?.results.some(entity => !entity.slug)) throw new Error('The API is older than this version of the site');
  return page;
}

const PAGE_SIZE = 100;

/** The whole catalogue, already in alphabetical order. */
export async function fetchAllEntities(locale: Locale): Promise<EntityCard[]> {
  const first = await fetchEntityPage(locale, PAGE_SIZE);
  if (!first) return [];
  const offsets = Array.from({ length: Math.ceil(first.count / PAGE_SIZE) - 1 }, (_, i) => (i + 1) * PAGE_SIZE);
  const rest = await Promise.all(offsets.map(offset => fetchEntityPage(locale, PAGE_SIZE, offset)));
  return [first, ...rest].flatMap(page => page?.results ?? []);
}

const retrySoon = unstable_cache(async () => Date.now(), ['catalogue-retry'], { revalidate: 60 });

/**
 * A page made during the build cannot fail because the API is unavailable: it is published
 * without that data and tried again within a minute. Later errors keep the last good page.
 */
export async function duringBuild<T>(load: () => Promise<T>): Promise<T | undefined> {
  try {
    return await load();
  } catch (error) {
    if (!isBuild()) throw error;
    await retrySoon();
    return undefined;
  }
}

export const fetchSitemapEntities = () => get<EntitySitemapRow[]>('/api/entities/sitemap/', 'es');

export const fetchComparison = (a: string, b: string, locale: Locale) =>
  get<EntityComparison>(`/api/entities/compare/${a}/${b}/`, locale);

/** Only what the cards show travels inside the HTML. */
