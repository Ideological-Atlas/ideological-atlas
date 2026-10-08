import type { Source } from '@/lib/client/models/Source';

/** Internal method references documented in the repository, never shown publicly. */
export const INTERNAL_SOURCE_IDS = new Set([
  'legacy-fixture-positions',
  'legacy-fixture-context',
  'editorial-blend-positions',
]);

export function domainOf(url: string) {
  try {
    return new URL(url).hostname.replace(/^www\./, '');
  } catch {
    return '';
  }
}

/** Keep only the sources of this item that are real documentary references. */
export function publicSources(sources: Source[], ids?: string[]) {
  const wanted = ids?.length ? sources.filter(source => ids.includes(source.uuid)) : sources;
  return wanted.filter(source => !INTERNAL_SOURCE_IDS.has(source.uuid));
}
