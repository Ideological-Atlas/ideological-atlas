import { notFound } from 'next/navigation';

import { ResourceManager } from '@/components/organisms/admin/ResourceManager';
import { ADMIN_RESOURCES, CONDITIONER_TYPES, type AdminResourceKey } from '@/lib/admin/config';

export default async function AdminResourcePage({ params }: { params: Promise<{ locale: string; resource: string }> }) {
  const { resource } = await params;
  const config = ADMIN_RESOURCES[resource as AdminResourceKey];

  if (!config) {
    notFound();
  }

  return <ResourceManager resource={config} conditionerTypes={CONDITIONER_TYPES} />;
}
