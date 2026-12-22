import { describe, expect, it } from 'vitest';
import { COMPARISONS, comparisonsOf, findComparison } from './comparisons';
import { LOCALES } from './seo';
import { sitemapXml } from './sitemap';

describe('curated comparisons', () => {
  it('has a readable and unique address in each language', () => {
    for (const locale of LOCALES) {
      const slugs = COMPARISONS.map(comparison => comparison.slug[locale]);
      expect(new Set(slugs).size).toBe(slugs.length);
      for (const slug of slugs) expect(slug).toMatch(/^[a-z0-9]+(-[a-z0-9]+)*-vs-[a-z0-9]+(-[a-z0-9]+)*$/);
    }
  });

  it('never compares an entity with itself or repeats a pair in reverse', () => {
    const pairs = COMPARISONS.map(({ a, b }) => [a.uuid, b.uuid].sort().join());
    expect(new Set(pairs).size).toBe(pairs.length);
    for (const { a, b } of COMPARISONS) expect(a.uuid).not.toBe(b.uuid);
  });

  it('finds a comparison by the address in either language', () => {
    const comparison = findComparison('comunismo-vs-socialismo');
    expect(comparison).toBeDefined();
    expect(findComparison('communism-vs-socialism')).toBe(comparison);
    expect(findComparison('socialismo-vs-comunismo')).toBeUndefined();
    expect(comparisonsOf(comparison!.a.uuid)).toContain(comparison);
  });
});

describe('sitemap', () => {
  it('lists every address with its two languages, and only the curated comparisons', () => {
    const xml = sitemapXml([{ uuid: 'u', slug_es: 'uno', slug_en: 'one', entity_type: 'figura' as never }]);
    expect(xml).toContain('/es/entities/uno</loc>');
    expect(xml).toContain('hreflang="en" href="https://ideologicalatlas.com/en/entities/one"');
    expect(xml.match(/<loc>[^<]*\/compare\/[^<]+<\/loc>/g)).toHaveLength(COMPARISONS.length * LOCALES.length);
  });
});
