import { notFound } from 'next/navigation';

import { listResource } from '@/app/[locale]/admin/actions';
import { ResourceManager, type AdminOption } from '@/components/organisms/admin/ResourceManager';
import { ADMIN_RESOURCES, CONDITIONER_TYPES, type AdminResourceKey } from '@/lib/admin/config';

async function loadOptions(resourceKey: AdminResourceKey): Promise<AdminOption[]> {
  try {
    const response = await listResource(resourceKey, { limit: '500' });
    return response.results.map(row => ({
      value: (row.uuid ?? row.id) as string | number,
      label: String(row.name ?? row.title ?? row.uuid ?? row.id),
    }));
  } catch {
    return [];
  }
}

export default async function AdminResourcePage({ params }: { params: Promise<{ locale: string; resource: string }> }) {
  const { resource } = await params;
  const config = ADMIN_RESOURCES[resource as AdminResourceKey];

  if (!config) {
    notFound();
  }

  const [rows, ...optionLists] = await Promise.all([
    listResource(resource, { limit: '200' }).catch(() => ({ count: 0, results: [] })),
    ...(['complexities', 'sections', 'axes', 'tags', 'religions', 'countries', 'regions'] as const).map(key =>
      loadOptions(key),
    ),
  ]);

  const optionKeys = ['complexities', 'sections', 'axes', 'tags', 'religions', 'countries', 'regions'] as const;

  const options = Object.fromEntries(optionKeys.map((key, index) => [key, optionLists[index] ?? []]));

  return (
    <ResourceManager resource={config} rows={rows.results} options={options} conditionerTypes={CONDITIONER_TYPES} />
  );
}
