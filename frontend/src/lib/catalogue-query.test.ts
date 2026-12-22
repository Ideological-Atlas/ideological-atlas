import { describe, expect, it } from 'vitest';
import { activeFilters, catalogueSearch, EMPTY_QUERY, parseCatalogueQuery } from './catalogue-query';

const parse = (search: string) => parseCatalogueQuery(new URLSearchParams(search));

describe('catalogue query', () => {
  it('leaves the plain address when there is nothing to remember', () => {
    expect(catalogueSearch(EMPTY_QUERY)).toBe('');
    expect(parse('')).toEqual(EMPTY_QUERY);
  });

  it('survives a trip through the address', () => {
    const query = { ...EMPTY_QUERY, q: 'Chávez & cía', type: 'figura', place: 'es', from: '-50', page: 3 };
    expect(parse(catalogueSearch(query))).toEqual(query);
    expect(activeFilters(query)).toBe(3);
  });

  it('ignores a page or a year that makes no sense', () => {
    expect(parse('page=-2&from=abc&to=19999')).toEqual(EMPTY_QUERY);
    expect(parse('page=1.5').page).toBe(1);
  });
});
