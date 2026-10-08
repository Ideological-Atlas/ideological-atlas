import { describe, expect, it } from 'vitest';
import { domainOf, publicSources } from './sources';
import type { Source } from '@/lib/client/models/Source';

const source = (uuid: string, title: string, url: string): Source => ({
  uuid,
  title,
  url,
  publisher: 'Editor',
  accessed: '2026-09-15',
  locator: '',
});

describe('documentary sources', () => {
  it('hides internal method references from the interface', () => {
    const sources = [
      source('legacy-fixture-positions', 'Legacy axis definitions (fixture import)', 'https://github.com/x'),
      source('legacy-fixture-context', 'Legacy contextual answers (fixture import)', 'https://github.com/y'),
      source('web-1', 'Constitución del Perú', 'https://www.congreso.gob.pe/constitucion'),
    ];
    const visible = publicSources(sources);
    expect(visible.map(item => item.uuid)).toEqual(['web-1']);
  });

  it('keeps only the sources requested by id', () => {
    const sources = [source('web-1', 'Uno', 'https://example.org/a'), source('web-2', 'Dos', 'https://example.org/b')];
    expect(publicSources(sources, ['web-2']).map(item => item.title)).toEqual(['Dos']);
    expect(publicSources(sources, ['legacy-fixture-positions'])).toEqual([]);
  });

  it('shows the bare domain and ignores invalid urls', () => {
    expect(domainOf('https://www.congreso.gob.pe/x')).toBe('congreso.gob.pe');
    expect(domainOf('not-a-url')).toBe('');
  });
});
