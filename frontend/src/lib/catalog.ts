import { OpenAPI } from '@/lib/client/core/OpenAPI';
import { IdeologiesService } from '@/lib/client/services/IdeologiesService';
import type { IdeologyList } from '@/lib/client/models/IdeologyList';
import { useAuthStore } from '@/store/useAuthStore';
import { cachedRead } from './read-cache';

export function requestScope(locale: string) {
  const { user, isAuthenticated } = useAuthStore.getState();
  return JSON.stringify([OpenAPI.BASE, locale, isAuthenticated ? user?.uuid : 'anonymous', user?.is_superuser]);
}

export function loadCatalog(locale: string): Promise<IdeologyList[]> {
  return cachedRead(`${requestScope(locale)}:ideologies`, async () => {
    const items: IdeologyList[] = [];
    let offset = 0;
    while (true) {
      const page = await IdeologiesService.ideologiesList(undefined, 100, offset);
      items.push(...page.results);
      if (!page.next || page.results.length === 0) return items;
      offset += page.results.length;
    }
  });
}
