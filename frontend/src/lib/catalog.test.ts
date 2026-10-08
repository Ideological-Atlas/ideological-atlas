import { afterEach, describe, expect, it, vi } from 'vitest';
import type { PaginatedIdeologyListList } from './client/models/PaginatedIdeologyListList';

const { ideologiesList } = vi.hoisted(() => ({ ideologiesList: vi.fn() }));

vi.mock('./client/services/IdeologiesService', () => ({
  IdeologiesService: { ideologiesList },
}));
vi.mock('@/store/useAuthStore', () => ({
  useAuthStore: { getState: () => ({ user: null, isAuthenticated: false }) },
}));

import { IDEOLOGY_PAGE_SIZE, loadIdeologyPage } from './catalog';

afterEach(() => {
  vi.clearAllMocks();
});

describe('ideology catalog pagination', () => {
  it('uses the API-supported page size for encyclopedia pages', async () => {
    const page = { count: 276, next: null, previous: null, results: [] } satisfies PaginatedIdeologyListList;
    ideologiesList.mockResolvedValue(page);

    await loadIdeologyPage('es', { ordering: 'name_asc', offset: 0 });

    expect(IDEOLOGY_PAGE_SIZE).toBe(24);
    expect(ideologiesList).toHaveBeenCalledWith(
      undefined,
      24,
      0,
      undefined,
      undefined,
      undefined,
      undefined,
      undefined,
      undefined,
      undefined,
      'name_asc',
    );
  });
});
