import Link from 'next/link';

import { listResource } from '@/app/[locale]/admin/actions';
import { ADMIN_RESOURCES, ADMIN_RESOURCE_ORDER } from '@/lib/admin/config';

export default async function AdminDashboardPage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;

  const counts = await Promise.all(
    ADMIN_RESOURCE_ORDER.map(async key => {
      try {
        const response = await listResource(key);
        return [key, response.count] as const;
      } catch {
        return [key, 0] as const;
      }
    }),
  );

  const countMap = Object.fromEntries(counts);

  return (
    <div className="flex flex-col gap-6">
      <header>
        <h1 className="text-foreground text-2xl font-semibold">Content panel</h1>
        <p className="text-muted-foreground text-sm">
          Manage the catalog of ideologies, axes, sections and conditioners.
        </p>
      </header>

      <div className="grid gap-3 md:grid-cols-3">
        {ADMIN_RESOURCE_ORDER.map(key => {
          const resource = ADMIN_RESOURCES[key];
          return (
            <Link
              key={key}
              href={`/${locale}/admin/${key}`}
              className="border-border bg-card hover:border-primary rounded-lg border p-4 transition-colors"
            >
              <p className="text-card-foreground text-sm font-semibold">{resource.label}</p>
              <p className="text-muted-foreground mt-1 text-xs">{resource.description}</p>
              <p className="text-primary mt-3 text-2xl font-bold">{countMap[key] ?? 0}</p>
            </Link>
          );
        })}
      </div>
    </div>
  );
}
