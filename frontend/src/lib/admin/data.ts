import { adminFetch } from '@/lib/admin/api';

export type AdminPage = {
  count: number;
  results: Record<string, unknown>[];
};

export type AdminOption = { value: string | number; label: string };

const OPTION_RESOURCES = ['complexities', 'sections', 'axes', 'tags', 'religions', 'countries', 'regions'] as const;

export async function listResource(resource: string, params: Record<string, string> = {}): Promise<AdminPage> {
  const query = new URLSearchParams(params).toString();
  return adminFetch<AdminPage>(`/api/admin/${resource}/${query ? `?${query}` : ''}`);
}

export async function loadAdminOptions(): Promise<Record<string, AdminOption[]>> {
  const lists = await Promise.all(
    OPTION_RESOURCES.map(async key => {
      try {
        const response = await listResource(key, { limit: '500' });
        const options: AdminOption[] = response.results.map(row => ({
          value: (row.uuid ?? row.id) as string | number,
          label: String(row.name ?? row.uuid ?? row.id),
        }));
        return [key, options] as const;
      } catch {
        return [key, [] as AdminOption[]] as const;
      }
    }),
  );

  return Object.fromEntries(lists);
}
