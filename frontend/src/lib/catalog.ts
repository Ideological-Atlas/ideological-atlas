import { OpenAPI } from '@/lib/client/core/OpenAPI';
import { IdeologiesService } from '@/lib/client/services/IdeologiesService';
import type { IdeologyList } from '@/lib/client/models/IdeologyList';
import type { PaginatedIdeologyListList } from '@/lib/client/models/PaginatedIdeologyListList';
import { useAuthStore } from '@/store/useAuthStore';
import { cachedRead } from './read-cache';

export function requestScope(locale: string) {
  const { user, isAuthenticated } = useAuthStore.getState();
  return JSON.stringify([OpenAPI.BASE, locale, isAuthenticated ? user?.uuid : 'anonymous', user?.is_superuser]);
}

export const IDEOLOGY_PAGE_SIZE = 24;
const FULL_CATALOG_PAGE_SIZE = 48;

export type IdeologyOrdering = 'name_asc' | 'name_desc';

export interface IdeologyPageQuery {
  country?: number;
  region?: number;
  religion?: string;
  tag?: string;
  tipo?: string;
  alcance?: string;
  epoca?: string;
  search?: string;
  ordering: IdeologyOrdering;
  offset: number;
}

export function loadIdeologyPage(locale: string, query: IdeologyPageQuery): Promise<PaginatedIdeologyListList> {
  return cachedRead(`${requestScope(locale)}:ideologies:${JSON.stringify(query)}`, () =>
    IdeologiesService.ideologiesList(
      query.country,
      IDEOLOGY_PAGE_SIZE,
      query.offset,
      query.region,
      query.religion,
      query.search,
      query.tag,
      query.tipo,
      query.alcance,
      query.epoca,
      query.ordering,
    ),
  );
}

export function loadCatalog(locale: string): Promise<IdeologyList[]> {
  return cachedRead(`${requestScope(locale)}:ideologies:all`, async () => {
    const items: IdeologyList[] = [];
    let offset = 0;
    while (true) {
      const page = await IdeologiesService.ideologiesList(undefined, FULL_CATALOG_PAGE_SIZE, offset);
      items.push(...page.results);
      if (!page.next || page.results.length === 0) return items;
      offset += page.results.length;
    }
  });
}
