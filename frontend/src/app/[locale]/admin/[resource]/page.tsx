import { notFound } from 'next/navigation';

import { ResourceManager } from '@/components/organisms/admin/ResourceManager';
import { RulesManager } from '@/components/organisms/admin/RulesManager';
import { ADMIN_RESOURCES, type AdminResourceKey } from '@/lib/admin/config';

export default async function AdminResourcePage({ params }: { params: Promise<{ resource: string }> }) {
  const { resource } = await params;
  if (resource === 'rules') return <RulesManager />;
  if (!Object.hasOwn(ADMIN_RESOURCES, resource)) notFound();
  return <ResourceManager resourceKey={resource as AdminResourceKey} />;
}
