/** Everything that defines a view of the encyclopedia. It lives in the address of the page. */
export interface CatalogueQuery {
  q: string;
  type: string;
  tradition: string;
  topic: string;
  place: string;
  from: string;
  to: string;
  page: number;
}

export const EMPTY_QUERY: CatalogueQuery = {
  q: '',
  type: '',
  tradition: '',
  topic: '',
  place: '',
  from: '',
  to: '',
  page: 1,
};

export const CATALOGUE_PAGE_SIZE = 24;
const TEXT_FIELDS = ['q', 'type', 'tradition', 'topic', 'place', 'from', 'to'] as const;
const FILTERS = TEXT_FIELDS.filter(field => field !== 'q');
export type CatalogueFilter = Exclude<(typeof TEXT_FIELDS)[number], 'q'>;

const YEAR = /^-?\d{1,4}$/;

export function parseCatalogueQuery(params: { get: (name: string) => string | null }): CatalogueQuery {
  const query = { ...EMPTY_QUERY };
  for (const field of TEXT_FIELDS) query[field] = params.get(field) ?? '';
  for (const field of ['from', 'to'] as const) if (!YEAR.test(query[field])) query[field] = '';
  const page = Number(params.get('page'));
  if (Number.isInteger(page) && page > 1) query.page = page;
  return query;
}

/** Leaves out what is empty, so the plain encyclopedia keeps its plain address. */
export function catalogueSearch(query: CatalogueQuery): string {
  const params = new URLSearchParams();
  for (const field of TEXT_FIELDS) if (query[field]) params.set(field, query[field]);
  if (query.page > 1) params.set('page', String(query.page));
  const text = params.toString();
  return text && `?${text}`;
}

export const activeFilters = (query: CatalogueQuery): number => FILTERS.filter(field => query[field]).length;
