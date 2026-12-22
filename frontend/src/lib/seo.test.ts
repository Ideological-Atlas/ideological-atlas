import { describe, expect, it } from 'vitest';
import { alternateUrls, localizedUrl, metaDescription, pageMetadata, POLITICAL_TEST_PATH, SITE_URL } from './seo';

describe('metaDescription', () => {
  it('keeps a short text and joins its lines', () => {
    expect(metaDescription('Una\n  frase corta. ')).toBe('Una frase corta.');
  });

  it('cuts at a word and within the length search engines show', () => {
    const cut = metaDescription('palabra '.repeat(40));
    expect(cut.length).toBeLessThanOrEqual(160);
    expect(cut).toMatch(/palabra…$/);
  });
});

describe('addresses', () => {
  it('uses the same path in both languages, or one for each', () => {
    expect(localizedUrl('en', '/about')).toBe(`${SITE_URL}/en/about`);
    expect(alternateUrls(POLITICAL_TEST_PATH)).toEqual({
      es: `${SITE_URL}/es/test-politico`,
      en: `${SITE_URL}/en/political-test`,
      'x-default': `${SITE_URL}/es/test-politico`,
    });
  });

  it('declares the canonical address and leaves private pages out of the index', () => {
    const metadata = pageMetadata({ locale: 'es', path: '/x', title: 'T', description: 'D', index: false });
    expect(metadata.alternates?.canonical).toBe(`${SITE_URL}/es/x`);
    expect(metadata.robots).toEqual({ index: false, follow: true });
  });
});
